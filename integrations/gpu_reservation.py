"""Release GPU1 Granite before a large Boltz prediction; no sequence changes."""

import os
from contextlib import contextmanager
import requests


@contextmanager
def reserve_structure_gpu(seconds):
    url = os.getenv('ONKORAG_GPU_ROUTER')
    if not url:
        yield
        return
    from urllib.parse import urlparse

    if urlparse(url).hostname not in {'127.0.0.1', 'localhost'}:
        raise ValueError('GPU router must be loopback')
    response = requests.post(url.rstrip('/') + '/gpu1/reserve', json={'seconds': seconds + 120}, timeout=600)
    response.raise_for_status()
    token = response.json()['token']
    try:
        yield
    finally:
        response = requests.post(url.rstrip('/') + '/gpu1/release', json={'token': token}, timeout=45)
        response.raise_for_status()
