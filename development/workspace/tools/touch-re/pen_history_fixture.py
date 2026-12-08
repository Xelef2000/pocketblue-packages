"""Validate a private recent-pen snapshot for explicit offline experiments.

Never treats a post-capture snapshot as proof of capture-time state.
"""
import base64
import hashlib
import struct


def validate_history(data):
    if not isinstance(data, bytes) or len(data) != 241:
        raise ValueError('Recent-pen history must contain exactly 241 bytes')
    magic, version, count, current, next_index = struct.unpack_from('<IHBBB', data)
    if magic != 0x4157 or version != 2 or count > 8 or current > 7 or next_index > 7:
        raise ValueError('Unsupported recent-pen history header')
    return data


def from_snapshot(snapshot, library_hash):
    if snapshot.get('library_sha256') != library_hash:
        raise ValueError('Snapshot library hash differs')
    history = snapshot['pen_history']
    data = validate_history(base64.b64decode(history['storage_key_1_base64'], validate=True))
    if hashlib.sha256(data).hexdigest() != history['storage_key_1_sha256']:
        raise ValueError('Recent-pen history hash differs')
    return data
