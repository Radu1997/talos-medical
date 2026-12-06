"""Authenticated JSON transport shared by inference providers. No response bodies in errors."""

from urllib.parse import urlparse
import http.client

import requests
import socket

from onkorag.privacy.egress import EgressPolicy


class ProviderError(RuntimeError):
    def __init__(self, message, *, status=None, retry_after=None, code=None):
        super().__init__(message)
        self.status, self.retry_after, self.code = status, retry_after, code


def transport_error_code(exc):
    """Classify nested requests/urllib3 failures without logging URLs or payloads."""
    if isinstance(exc, requests.exceptions.SSLError):
        return 'tls_error'
    if isinstance(exc, requests.ConnectTimeout):
        return 'connect_timeout'
    if isinstance(exc, requests.ReadTimeout):
        return 'read_timeout'
    pending, seen = [exc], set()
    while pending:
        error = pending.pop()
        if id(error) in seen:
            continue
        seen.add(id(error))
        if isinstance(error, socket.gaierror):
            return 'dns_error'
        if isinstance(error, ConnectionResetError):
            return 'connection_reset'
        if isinstance(error, (http.client.RemoteDisconnected, http.client.IncompleteRead)):
            return 'connection_reset'
        if isinstance(error, TimeoutError):
            return 'read_timeout'
        pending.extend(
            x
            for x in (getattr(error, 'reason', None), error.__cause__, error.__context__, *error.args)
            if isinstance(x, BaseException)
        )
    if isinstance(exc, requests.exceptions.ChunkedEncodingError):
        return 'connection_reset'
    return 'connection_error' if isinstance(exc, requests.ConnectionError) else 'request_error'


def post_json(url, payload, token, timeout, egress: EgressPolicy):
    egress.check(url)
    parsed = urlparse(url)
    if parsed.username or parsed.password or parsed.query or parsed.fragment:
        raise ValueError("Inference endpoint must not contain credentials, query or fragment")
    if parsed.scheme != "https" and parsed.hostname not in ("localhost", "127.0.0.1"):
        raise ValueError("Remote inference requires HTTPS")
    headers = {"Authorization": f"Bearer {token}"} if token else {}
    # Separate connection establishment from the longer inference read budget.
    request_timeout = (min(10.0, timeout), timeout) if isinstance(timeout, (int, float)) else timeout
    try:
        response = requests.post(
            url, json=payload, headers=headers, timeout=request_timeout, allow_redirects=False
        )
    except requests.RequestException as exc:
        code = transport_error_code(exc)
        raise ProviderError("Inference request failed (connection or timeout)", code=code) from None
    if not 200 <= response.status_code < 300:
        # Only expose recognized codes and numeric timing, never response text.
        code = None
        try:
            body = response.json()
            detail = body.get("detail")
            if (
                response.status_code == 503
                and detail == "GPU ran out of memory; retry with a shorter clinical context"
            ):
                code = "gpu_out_of_memory"
            error = body.get("error", {})
            if isinstance(error, dict):
                known = {"insufficient_quota", "rate_limit_exceeded", "billing_hard_limit_reached"}
                for key in ("code", "type"):
                    value = error.get(key)
                    if isinstance(value, str) and value in known:
                        code = value
                        break
        except (ValueError, AttributeError):
            pass
        retry_after = None
        try:
            value = float(getattr(response, "headers", {}).get("Retry-After", "nan"))
            if 0 <= value < float("inf"):
                retry_after = value
        except (ValueError, TypeError):
            pass
        detail = f" ({code})" if code else ""
        raise ProviderError(
            f"Inference provider {parsed.hostname} returned HTTP {response.status_code}{detail}",
            status=response.status_code,
            retry_after=retry_after,
            code=code,
        )
    try:
        return response.json()
    except ValueError:
        raise ProviderError("Inference provider returned invalid JSON") from None
