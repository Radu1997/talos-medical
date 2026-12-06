"""Read-only access to the OnkoRAG Elasticsearch variant index (Talos evidence layer).

The index is a *derived* view: `data/development-agent/specialists.sqlite` and
`artifacts/` remain the system of record.  This module is deliberately small and
dependency-free (stdlib urllib) so Talos can degrade gracefully when the index is
unreachable.

Configuration (first match wins):
  1. environment ONKORAG_ES_URL / ONKORAG_ES_USER / ONKORAG_ES_PASSWORD
  2. config/local.toml [variant_index] base_url / username / password / timeout
  3. config/local.toml [vultr] elasticsearch_password, default http://127.0.0.1:9200

All functions accept an optional ``settings`` dict (from load_settings) so callers and
tests can inject a fake endpoint.  No secrets are ever returned in documents.
"""
from __future__ import annotations

import base64
import json
import os
import tomllib
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path

DEFAULT_BASE_URL = 'http://127.0.0.1:9200'
VARIANTS_INDEX = 'onkorag-variants-v1'
REPAIR_INDEX = 'onkorag-variant-repair-2026-11-21'
COHORT_INDEX = 'onkorag-cohort-records-v1'
ROOT = Path(__file__).resolve().parents[3]


def load_settings(root=None):
    """Resolve index connection settings without raising on a missing config file."""
    root = Path(root) if root is not None else ROOT
    cfg = {}
    path = root / 'config' / 'local.toml'
    if path.is_file():
        data = tomllib.loads(path.read_text(encoding='utf-8-sig'))
        cfg = data.get('variant_index') or data.get('vultr') or {}
        if not isinstance(cfg, dict):
            cfg = {}
    base = os.environ.get('ONKORAG_ES_URL') or cfg.get('base_url') or DEFAULT_BASE_URL
    user = os.environ.get('ONKORAG_ES_USER') or cfg.get('username') or 'elastic'
    password = os.environ.get('ONKORAG_ES_PASSWORD') or cfg.get('password') or cfg.get('elasticsearch_password') or ''
    timeout = cfg.get('timeout') or 8
    return {
        'base_url': str(base).rstrip('/'),
        'username': str(user),
        'password': str(password),
        'timeout': float(timeout),
    }


def _auth(settings):
    token = base64.b64encode(
        (str(settings.get('username', 'elastic')) + ':' + str(settings.get('password', ''))).encode('utf-8')
    ).decode('ascii')
    return 'Basic ' + token


def _request(settings, path, body=None):
    """Return decoded JSON or raise RuntimeError with a bounded message."""
    data = json.dumps(body).encode('utf-8') if body is not None else None
    headers = {'Authorization': _auth(settings), 'Content-Type': 'application/json'}
    url = str(settings.get('base_url', DEFAULT_BASE_URL)).rstrip('/') + path
    request = urllib.request.Request(url, data=data, method='POST' if data else 'GET', headers=headers)
    try:
        with urllib.request.urlopen(request, timeout=float(settings.get('timeout', 8))) as response:
            return json.loads(response.read() or b'{}')
    except urllib.error.HTTPError as exc:
        raise RuntimeError('variant index HTTP ' + str(exc.code)) from None
    except (urllib.error.URLError, OSError, ValueError):
        raise RuntimeError('variant index unreachable') from None


def _check_text(value, name):
    if not isinstance(value, str) or not value.strip():
        raise ValueError(name + ' must be a non-empty string')
    return value.strip()


def health(settings=None):
    """{'available': bool, 'status': str|None, 'counts': {index: int|None}}"""
    settings = settings or load_settings()
    try:
        cluster = _request(settings, '/_cluster/health')
        counts = {}
        for index in (VARIANTS_INDEX, REPAIR_INDEX, COHORT_INDEX):
            counts[index] = _request(settings, '/' + index + '/_count').get('count')
        return {'available': True, 'status': cluster.get('status'), 'counts': counts}
    except RuntimeError:
        return {'available': False, 'status': None, 'counts': {}}


def counts(settings=None):
    settings = settings or load_settings()
    return {index: _request(settings, '/' + index + '/_count').get('count')
            for index in (VARIANTS_INDEX, REPAIR_INDEX, COHORT_INDEX)}


def search(settings=None, gene=None, effect_class=None, min_pathogenicity=None, text=None, size=20):
    """Filtered variant search; returns {'total': int, 'hits': [documents]}."""
    settings = settings or load_settings()
    if size is None or isinstance(size, bool) or not isinstance(size, int) or not 1 <= size <= 1000:
        raise ValueError('size must be an integer between 1 and 1000')
    must = []
    if gene is not None:
        must.append({'term': {'gene': _check_text(gene, 'gene')}})
    if effect_class is not None:
        if effect_class not in ('missense', 'nonsense', 'frameshift', 'synonymous'):
            raise ValueError('effect_class must be missense, nonsense, frameshift or synonymous')
        must.append({'term': {'effect_class': effect_class}})
    if min_pathogenicity is not None:
        if isinstance(min_pathogenicity, bool) or not isinstance(min_pathogenicity, (int, float)) \
                or not 0.0 <= float(min_pathogenicity) <= 1.0:
            raise ValueError('min_pathogenicity must be a number between 0 and 1')
        must.append({'range': {'pathogenicity': {'gte': float(min_pathogenicity)}}})
    if text is not None:
        must.append({'query_string': {'query': _check_text(text, 'text'), 'default_field': 'hgvs'}})
    body = {'size': size,
            'query': {'bool': {'filter': must}} if must else {'match_all': {}},
            'sort': [{'pathogenicity': {'order': 'desc', 'missing': '_last'}},
                     {'doc_id': {'order': 'asc'}}]}
    result = _request(settings, '/' + VARIANTS_INDEX + '/_search', body)
    return {'total': result['hits']['total']['value'],
            'hits': [hit['_source'] for hit in result['hits']['hits']]}


def document(settings=None, doc_id=None):
    """One variant document by ``case|gene|hgvs`` (None when absent)."""
    settings = settings or load_settings()
    doc_id = _check_text(doc_id, 'doc_id')
    try:
        result = _request(settings, '/' + VARIANTS_INDEX + '/_doc/' + urllib.parse.quote(doc_id, safe=''))
    except RuntimeError as exc:
        if 'HTTP 404' in str(exc):
            return None
        raise
    return result.get('_source')


def case_variants(settings=None, case_id=None):
    """All variant documents for one case, ordered by gene."""
    settings = settings or load_settings()
    case_id = _check_text(case_id, 'case_id')
    body = {'size': 100, 'query': {'term': {'case_id': case_id}}, 'sort': [{'gene': 'asc'}]}
    result = _request(settings, '/' + VARIANTS_INDEX + '/_search', body)
    return [hit['_source'] for hit in result['hits']['hits']]


def repair_record(settings=None, doc_id=None):
    """The audit record for a repaired label (old -> new + external verification)."""
    settings = settings or load_settings()
    doc_id = _check_text(doc_id, 'doc_id')
    try:
        result = _request(settings, '/' + REPAIR_INDEX + '/_doc/' + urllib.parse.quote(doc_id, safe=''))
    except RuntimeError as exc:
        if 'HTTP 404' in str(exc):
            return None
        raise
    return result.get('_source')


def cohort_record(settings=None, doc_id=None):
    """One of the 293 full-cohort records (scored / propagated / unscored)."""
    settings = settings or load_settings()
    doc_id = _check_text(doc_id, 'doc_id')
    try:
        result = _request(settings, '/' + COHORT_INDEX + '/_doc/' + urllib.parse.quote(doc_id, safe=''))
    except RuntimeError as exc:
        if 'HTTP 404' in str(exc):
            return None
        raise
    return result.get('_source')
