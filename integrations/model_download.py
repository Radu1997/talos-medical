"""Bounded, resumable HTTP-range transfers with final artifact verification."""

from concurrent.futures import ThreadPoolExecutor, as_completed
from onkorag.core.artifacts import file_sha256
from pathlib import Path
import time
import requests


def verify(path, size, sha256=None):
    path = Path(path)
    if not path.is_file() or path.stat().st_size != size:
        return False
    if sha256:
        return file_sha256(path) == sha256
    return True


def download_ranges(
    url,
    destination,
    size,
    sha256,
    *,
    chunk_bytes=8 * 1024 * 1024,
    workers=8,
    retries=5,
    progress=None,
    request=requests.get,
):
    dest = Path(destination)
    dest.parent.mkdir(parents=True, exist_ok=True)
    if size <= 0 or chunk_bytes <= 0 or retries < 1:
        raise ValueError('Invalid download settings')
    if verify(dest, size, sha256):
        return dest
    partial = dest.with_suffix(dest.suffix + '.partial')
    offset = partial.stat().st_size if partial.exists() else 0
    if offset > size:
        raise ValueError('Partial file exceeds expected size')
    chunks = dest.with_suffix(dest.suffix + '.chunks')
    chunks.mkdir(exist_ok=True)
    ranges = [(start, min(start + chunk_bytes, size) - 1) for start in range(offset, size, chunk_bytes)]

    def fetch(bounds):
        start, end = bounds
        target = chunks / f'{start}-{end}.part'
        expected = end - start + 1
        if target.exists() and target.stat().st_size == expected:
            return target, expected
        for attempt in range(retries):
            temp = target.with_suffix('.tmp')
            try:
                with request(
                    url, headers={'Range': f'bytes={start}-{end}'}, stream=True, timeout=(20, 60)
                ) as r:
                    r.raise_for_status()
                    if (
                        r.status_code != 206
                        or r.headers.get('Content-Range') != f'bytes {start}-{end}/{size}'
                    ):
                        raise ValueError('Server did not honor the exact requested byte range')
                    written = 0
                    with temp.open('wb') as f:
                        for block in r.iter_content(1024 * 256):
                            written += len(block)
                            if written > expected:
                                raise ValueError('Range response exceeded requested length')
                            f.write(block)
                    if written != expected:
                        raise OSError('Incomplete range response')
                temp.replace(target)
                return target, expected
            except (requests.RequestException, OSError):
                if attempt + 1 == retries:
                    raise
                time.sleep(min(2**attempt, 10))
        raise RuntimeError('Unreachable download state')

    complete = offset
    with ThreadPoolExecutor(max_workers=workers) as pool:
        futures = [pool.submit(fetch, bounds) for bounds in ranges]
        for future in as_completed(futures):
            _, count = future.result()
            complete += count
            if progress:
                progress(complete, size)
    # Assemble to a separate file: interruption cannot change the resume prefix.
    assembled = dest.with_suffix(dest.suffix + '.assembled')
    with assembled.open('wb') as output:
        if offset:
            with partial.open('rb') as prefix:
                while block := prefix.read(1024 * 1024):
                    output.write(block)
        for start, end in ranges:
            with (chunks / f'{start}-{end}.part').open('rb') as f:
                while block := f.read(1024 * 1024):
                    output.write(block)
    if not verify(assembled, size, sha256):
        raise ValueError('Downloaded artifact size or SHA256 mismatch')
    assembled.replace(dest)
    return dest
