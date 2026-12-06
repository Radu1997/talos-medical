"""Encode strict Elasticsearch mappings and bounded gzip bulk parts for offline publication."""

import gzip
import hashlib
import json


def compact(value):
    return json.dumps(value, separators=(',', ':'), ensure_ascii=False, allow_nan=False)


def mapping(fields, objects=()):
    return {
        'mappings': {
            'dynamic': 'strict',
            'properties': {
                **{k: {'type': 'keyword'} for k in fields},
                **{k: {'type': 'object', 'enabled': False} for k in objects},
            },
        }
    }


class BulkWriter:
    """Bound uncompressed bytes per Elasticsearch request."""

    def __init__(self, path, index):
        self.path, self.index = path, index
        self.file, self.bytes, self.parts, self.count = None, 0, 0, 0

    def add(self, identity, document):
        key = hashlib.sha256(compact(identity).encode()).hexdigest()
        header = {'index': {'_index': self.index, '_id': key}}
        data = (compact(header) + '\n' + compact(document) + '\n').encode()
        if self.file is None or self.bytes + len(data) > 16 * 1024**2:
            self.close()
            self.parts += 1
            self.file = gzip.open(
                self.path / f'{self.index}-{self.parts:04}.ndjson.gz', 'wb', compresslevel=1
            )
            self.bytes = 0
        self.file.write(data)
        self.bytes += len(data)
        self.count += 1

    def close(self):
        if self.file:
            self.file.close()
            self.file = None
