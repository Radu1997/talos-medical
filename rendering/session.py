"""On-demand 3D render sessions with automatic GPU lifecycle.

A session is created when a specimen is selected, owns a render backend (local
CPU or an ephemeral Vultr GPU runtime), and is torn down when the viewer closes
or the idle timeout expires. The manager never leaves an instance running.
"""
from __future__ import annotations

import io
import re
import threading
import time
import uuid
from pathlib import Path

SESSION_ID = re.compile(r"^[A-Za-z0-9_-]{6,64}$")
SPECIMEN_ID = re.compile(r"^[A-Za-z0-9_-]{1,64}$")
DEFAULT_TTL_SECONDS = 900


def _safe_specimen(specimen_id):
    if not isinstance(specimen_id, str) or SPECIMEN_ID.fullmatch(specimen_id) is None:
        raise ValueError("specimen_id must be 1-64 characters of letters, digits, - or _")
    return specimen_id


class RenderSessionError(RuntimeError):
    pass


class RenderBackend:
    """Backend contract: start, frame, shutdown."""

    name = "base"
    device = "unknown"

    def start(self, specimen_id, artifact_path):
        raise NotImplementedError

    def frame(self, **params):
        raise NotImplementedError

    def shutdown(self):
        raise NotImplementedError


class LocalVolumeBackend(RenderBackend):
    """CPU volume renderer over the tissue-3d artifacts."""

    name = "local"
    device = "cpu"

    def __init__(self, artifacts_root):
        self.artifacts_root = Path(artifacts_root)
        self._volumes = {}
        self._step = None

    def _load(self, specimen_id):
        root = self.artifacts_root
        steps = root / ("segmentation-%s-steps.npz" % specimen_id)
        single = root / ("segmentation-%s.npz" % specimen_id)
        if steps.is_file():
            import numpy as np
            data = np.load(steps, allow_pickle=False)
            self._volumes = {key: data[key] for key in data.files}
            keys = sorted(self._volumes)
            self._step = keys[-1] if keys else None
            return
        if single.is_file():
            import numpy as np
            data = np.load(single, allow_pickle=False)
            self._volumes = {"classes": data["classes"]}
            self._step = "classes"
            return
        raise RenderSessionError("specimen artifact not found: " + specimen_id)

    def start(self, specimen_id, artifact_path):
        self._load(specimen_id)
        if not self._volumes:
            raise RenderSessionError("specimen volume is empty")
        return {"device": self.device, "transport": "local"}

    def _classes(self, step):
        if step is None:
            return self._volumes[self._step]
        key = "step%s" % step if ("step%s" % step) in self._volumes else step
        if key not in self._volumes:
            raise RenderSessionError("step not available: " + str(step))
        return self._volumes[key]

    def frame(self, step=None, yaw=0.72, pitch=0.34, hidden=(), mode="volume",
              position=32, width=560, height=420):
        classes = self._classes(step)
        hidden = {int(value) for value in (hidden or ())}
        if mode == "section":
            from onkorag.imaging.volume_render import render_section
            image = render_section(classes, orientation="axial", position=position, hidden=hidden)
            buffer = io.BytesIO()
            image.save(buffer, format="PNG")
            return buffer.getvalue()
        from onkorag.imaging.volume_render import render_volume_png
        return render_volume_png(classes, yaw=float(yaw), pitch=float(pitch), hidden=hidden,
                                 width=int(width), height=int(height), steps=44)

    def shutdown(self):
        self._volumes = {}
        self._step = None


class RenderSessionManager:
    def __init__(self, artifacts_root, backend_factory, ttl_seconds=DEFAULT_TTL_SECONDS,
                 clock=time.time):
        self.artifacts_root = Path(artifacts_root)
        self.backend_factory = backend_factory
        self.ttl_seconds = int(ttl_seconds)
        if self.ttl_seconds < 30:
            raise ValueError("ttl_seconds must be at least 30")
        self.clock = clock
        self._sessions = {}
        self._lock = threading.RLock()
        self._stop = threading.Event()
        self._reaper = threading.Thread(target=self._reap_loop, name="render-reaper", daemon=True)
        self._reaper.start()

    @staticmethod
    def _public(session):
        return {key: value for key, value in session.items() if key != "backend"}

    # -- public API -------------------------------------------------------
    def start(self, specimen_id):
        specimen = _safe_specimen(specimen_id)
        with self._lock:
            for session in self._sessions.values():
                if session["specimen_id"] == specimen and session["state"] in ("provisioning", "ready"):
                    return self._public(session)
            session_id = uuid.uuid4().hex[:16]
            session = {"id": session_id, "specimen_id": specimen, "state": "provisioning",
                       "backend": None, "device": None, "transport": None, "error": None,
                       "created": self.clock(), "last_used": self.clock()}
            self._sessions[session_id] = session
            thread = threading.Thread(target=self._provision, args=(session_id,),
                                      name="render-start-" + session_id, daemon=True)
            thread.start()
            return self._public(session)

    def get(self, session_id):
        self._reap()
        with self._lock:
            session = self._sessions.get(session_id)
            if session is None:
                raise RenderSessionError("unknown render session")
            return self._public(session)

    def frame(self, session_id, **params):
        self._reap()
        with self._lock:
            session = self._sessions.get(session_id)
            if session is None:
                raise RenderSessionError("unknown render session")
            if session["state"] != "ready":
                raise RenderSessionError("session is not ready: " + session["state"])
            backend = session["backend"]
            session["last_used"] = self.clock()
        return backend.frame(**params)

    def close(self, session_id):
        with self._lock:
            session = self._sessions.get(session_id)
            if session is None:
                return {"id": session_id, "state": "closed", "already_closed": True}
            if session["state"] in ("closed", "failed"):
                return {"id": session_id, "state": session["state"], "already_closed": True}
            session["state"] = "closing"
            backend = session["backend"]
        error = None
        if backend is not None:
            try:
                backend.shutdown()
            except Exception as exc:  # noqa: BLE001
                error = type(exc).__name__ + ": " + str(exc)[:200]
        with self._lock:
            session["backend"] = None
            session["state"] = "closed" if error is None else "failed"
            session["error"] = error
        return {"id": session_id, "state": session["state"], "error": error}

    def close_all(self):
        self._stop.set()
        with self._lock:
            ids = list(self._sessions)
        for session_id in ids:
            self.close(session_id)

    def snapshot(self):
        with self._lock:
            return [self._public(session) for session in self._sessions.values()]

    # -- internals --------------------------------------------------------
    def _provision(self, session_id):
        with self._lock:
            session = self._sessions[session_id]
            specimen = session["specimen_id"]
        backend = None
        try:
            artifact = self._artifact_path(specimen)
            backend = self.backend_factory()
            info = backend.start(specimen, artifact)
            with self._lock:
                cancelled = session["state"] in ("closing", "closed")
                if not cancelled:
                    session["backend"] = backend
                    session["state"] = "ready"
                    session["device"] = info.get("device", getattr(backend, "device", "unknown"))
                    session["transport"] = info.get("transport", "local")
                    session["last_used"] = self.clock()
            if cancelled:
                backend.shutdown()
        except Exception as exc:  # noqa: BLE001
            if backend is not None:
                try:
                    backend.shutdown()
                except Exception:  # noqa: BLE001
                    pass
            with self._lock:
                session["backend"] = None
                session["state"] = "failed"
                session["error"] = type(exc).__name__ + ": " + str(exc)[:300]

    def _artifact_path(self, specimen):
        root = self.artifacts_root
        for name in ("segmentation-%s-steps.npz" % specimen, "segmentation-%s.npz" % specimen):
            path = root / name
            if path.is_file():
                return path
        raise RenderSessionError("specimen artifact not found: " + specimen)

    def _reap(self):
        now = self.clock()
        with self._lock:
            expired = [session["id"] for session in self._sessions.values()
                       if session["state"] == "ready" and now - session["last_used"] > self.ttl_seconds]
        for session_id in expired:
            self.close(session_id)

    def _reap_loop(self):
        while not self._stop.wait(30.0):
            try:
                self._reap()
            except Exception:  # noqa: BLE001
                continue
