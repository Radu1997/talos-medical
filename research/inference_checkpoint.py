"""Atomic, exact-request checkpoints for deterministic cohort inference."""

import hashlib
import json
from pathlib import Path
from .atomic_io import write_json


class CheckpointedLLM:
    def __init__(self, llm, directory, identity):
        self.llm = llm
        self.directory = Path(directory)
        self.directory.mkdir(parents=True, exist_ok=True)
        self.identity = identity

    def complete_json(self, system, user):
        key = hashlib.sha256(
            json.dumps([self.identity, system, user], ensure_ascii=False, sort_keys=True).encode()
        ).hexdigest()
        path = self.directory / (key + '.json')
        if path.exists():
            try:
                saved = json.loads(path.read_text(encoding='utf-8'))
                if (
                    saved.get('request_sha256') == key
                    and isinstance(saved.get('response'), dict)
                    and not saved['response'].get('generation_error')
                ):
                    return saved['response']
            except (ValueError, OSError):
                pass
        response = self.llm.complete_json(system, user)
        if not isinstance(response, dict):
            raise ValueError('Cannot checkpoint a non-object response')
        if response.get('generation_error'):
            return response
        write_json(path, {'request_sha256': key, 'response': response})
        return response

    def complete_text(self, system, user):
        key = hashlib.sha256(
            json.dumps(
                [self.identity, 'plain-text-v1', system, user], ensure_ascii=False, sort_keys=True
            ).encode()
        ).hexdigest()
        path = self.directory / (key + '.json')
        if path.exists():
            saved = json.loads(path.read_text(encoding='utf-8'))
            if saved.get('request_sha256') == key and isinstance(saved.get('response'), str):
                return saved['response']
        response = self.llm.complete_text(system, user)
        if not isinstance(response, str) or not response.strip():
            raise ValueError('Cannot checkpoint empty text')
        # Failed provider attempts must remain retryable on a later run.
        if not response.startswith('UNRESOLVED: Provider'):
            write_json(path, {'request_sha256': key, 'response': response})
        return response
