"""Talos scrum-master agent.

Synchronizes the local backlog to Jira when JIRA_BASE_URL, JIRA_EMAIL and
JIRA_API_TOKEN are configured. Otherwise writes a local ledger and reports
Jira as unconfigured.

The post-prompt hook records the latest prompt/result and re-syncs the backlog.
"""
from __future__ import annotations

import argparse
import datetime as dt
import json
import os
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
BACKLOG = ROOT / "jira/backlog.json"
LEDGER = ROOT / "jira/scrum-ledger.json"


def load_backlog(path=BACKLOG):
    data = json.loads(Path(path).read_bytes())
    if not data.get("goals"):
        raise ValueError("backlog must contain goals")
    return data


def flatten(backlog):
    rows = []
    for goal in backlog["goals"]:
        rows.append({"kind": "goal", "epic": goal["epic"], "summary": goal["goal"],
                     "status": goal["status"], "goal_id": goal["id"]})
        for subgoal in goal["subgoals"]:
            rows.append({"kind": "subgoal", "epic": goal["epic"], "summary": subgoal["summary"],
                         "status": subgoal["status"], "goal_id": goal["id"]})
    return rows


def local_sync(backlog, reason="jira not configured"):
    rows = flatten(backlog)
    payload = {
        "schema": "talos.scrum-ledger.v1",
        "clinical_release": False,
        "jira": {"status": "unconfigured", "reason": reason},
        "synced_at": dt.datetime.now(dt.timezone.utc).isoformat(),
        "goals": len(backlog["goals"]),
        "subgoals": sum(len(goal["subgoals"]) for goal in backlog["goals"]),
        "items": rows,
    }
    LEDGER.parent.mkdir(parents=True, exist_ok=True)
    LEDGER.write_text(json.dumps(payload, indent=2, sort_keys=True) + "\n")
    return payload


def jira_sync(backlog, base, email, token):
    import requests
    from requests.auth import HTTPBasicAuth

    session = requests.Session()
    session.auth = HTTPBasicAuth(email, token)
    base = base.rstrip("/")
    project_key = backlog["project"]["key"]
    project = session.get(base + f"/rest/api/3/project/{project_key}", timeout=30)
    if project.status_code >= 400:
        raise RuntimeError(f"project lookup failed: {project.status_code} {project.text[:300]}")
    project_key = project.json()["key"]
    fields = session.get(base + "/rest/api/3/field", timeout=30).json()
    epic_link = next((row["id"] for row in fields if row.get("name") == "Epic Link"), None)
    epics = {}
    for goal in backlog["goals"]:
        search = session.get(base + "/rest/api/3/search/jql",
                             params={"jql": f'project="{project_key}" AND summary ~ "\\"{goal["goal"]}\\""',
                                     "maxResults": 10}, timeout=30)
        issues = search.json().get("issues", []) if search.ok else []
        existing = next((row["key"] for row in issues
                         if row["fields"]["summary"].strip().lower() == goal["goal"].strip().lower()), None)
        if existing:
            epics[goal["id"]] = existing
            continue
        created = session.post(base + "/rest/api/3/issue", json={"fields": {
            "project": {"key": project_key}, "summary": goal["goal"], "issuetype": {"name": "Epic"},
            "description": {"type": "doc", "version": 1, "content": [
                {"type": "paragraph", "content": [{"type": "text", "text": goal["goal"]}]}]}}}, timeout=30)
        if created.status_code >= 400:
            raise RuntimeError(f"epic create failed: {created.text[:300]}")
        epics[goal["id"]] = created.json()["key"]
    for goal in backlog["goals"]:
        for subgoal in goal["subgoals"]:
            search = session.get(base + "/rest/api/3/search/jql",
                                 params={"jql": f'project="{project_key}" AND summary ~ "\\"{subgoal["summary"]}\\""',
                                         "maxResults": 10}, timeout=30)
            issues = search.json().get("issues", []) if search.ok else []
            if any(row["fields"]["summary"].strip().lower() == subgoal["summary"].strip().lower() for row in issues):
                continue
            fields_payload = {"project": {"key": project_key}, "summary": subgoal["summary"],
                              "issuetype": {"name": "Task"}, "labels": [subgoal["status"], "talos"],
                              "description": {"type": "doc", "version": 1, "content": [
                                  {"type": "paragraph", "content": [{"type": "text", "text": subgoal["summary"]}]}]}}
            if epic_link:
                fields_payload[epic_link] = epics[goal["id"]]
            created = session.post(base + "/rest/api/3/issue", json={"fields": fields_payload}, timeout=30)
            if created.status_code >= 400:
                raise RuntimeError(f"issue create failed: {created.text[:300]}")
    return {"status": "synced", "project": project_key,
            "epics": len(backlog["goals"]),
            "subgoals": sum(len(goal["subgoals"]) for goal in backlog["goals"])}


def sync(backlog=None):
    backlog = backlog or load_backlog()
    base = os.environ.get("JIRA_BASE_URL")
    email = os.environ.get("JIRA_EMAIL")
    token = os.environ.get("JIRA_API_TOKEN")
    if not (base and email and token):
        return local_sync(backlog, "JIRA_BASE_URL, JIRA_EMAIL and JIRA_API_TOKEN not set")
    try:
        return jira_sync(backlog, base, email, token)
    except Exception as exc:  # noqa: BLE001
        payload = local_sync(backlog, "jira sync failed: " + str(exc)[:300])
        payload["jira"]["status"] = "failed"
        LEDGER.write_text(json.dumps(payload, indent=2, sort_keys=True) + "\n")
        return payload


def after_prompt(prompt, result, ok=True):
    ledger = sync()
    events = []
    if LEDGER.exists():
        previous = json.loads(LEDGER.read_bytes())
        events = previous.get("events", [])
    events.append({"at": dt.datetime.now(dt.timezone.utc).isoformat(),
                   "prompt": prompt[:500], "result": result[:500], "ok": bool(ok)})
    ledger["events"] = events[-50:]
    ledger["last_prompt"] = events[-1]
    LEDGER.write_text(json.dumps(ledger, indent=2, sort_keys=True) + "\n")
    return ledger


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--sync", action="store_true")
    parser.add_argument("--after-prompt", action="store_true")
    parser.add_argument("--prompt", default="")
    parser.add_argument("--result", default="")
    parser.add_argument("--failed", action="store_true")
    args = parser.parse_args()
    if args.after_prompt:
        payload = after_prompt(args.prompt, args.result, ok=not args.failed)
    else:
        payload = sync()
    print(json.dumps({key: payload.get(key) for key in ("jira", "goals", "subgoals", "synced_at")}, indent=2))


if __name__ == "__main__":
    main()
