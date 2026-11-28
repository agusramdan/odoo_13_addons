#!/usr/bin/env python3
"""Read-only consistency checks, not authorization or an execution controller."""
import hashlib
import json
import os
import re
import stat
import sys


# ponytail: bounded in-memory reads; raise limits only for reviewed workloads.
INPUT_LIMIT = 1024 * 1024
ARTIFACT_LIMIT = 32 * 1024 * 1024
LEDGER_LIMIT = 1024


def read_regular(path, limit):
    if not isinstance(path, str) or not path.startswith('/') or '\x00' in path:
        raise ValueError('absolute path required')
    parts = path.split('/')[1:]
    if not parts or any(part in ('', '.', '..') for part in parts):
        raise ValueError('invalid path component')
    directory = os.open('/', os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW)
    try:
        for part in parts[:-1]:
            child = os.open(part, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW | os.O_NONBLOCK, dir_fd=directory)
            os.close(directory)
            directory = child
        fd = os.open(parts[-1], os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK, dir_fd=directory)
        try:
            info = os.fstat(fd)
            if not stat.S_ISREG(info.st_mode) or info.st_size > limit:
                raise ValueError('not a bounded regular file')
            with os.fdopen(fd, 'rb') as stream:
                fd = -1
                data = stream.read(limit + 1)
            if len(data) > limit:
                raise ValueError('file too large')
            return data
        finally:
            if fd != -1:
                os.close(fd)
    finally:
        os.close(directory)


def artifact(value):
    if not isinstance(value, dict):
        return False
    path, digest = value.get('path'), value.get('sha256')
    if not isinstance(path, str) or not isinstance(digest, str) or not re.fullmatch('[0-9a-f]{64}', digest):
        return False
    try:
        return hashlib.sha256(read_regular(path, ARTIFACT_LIMIT)).hexdigest() == digest
    except (OSError, ValueError):
        return False


def checks(data):
    if not isinstance(data, dict):
        return 'invalid input'
    if not isinstance(data.get('task'), str) or not re.fullmatch(r'[A-Za-z0-9][A-Za-z0-9_-]{0,63}', data['task']):
        return 'task invalid'
    if not artifact(data.get('candidate')):
        return 'candidate invalid'
    maximum, history = data.get('max_attempts'), data.get('historical_attempts')
    if type(maximum) is not int or maximum < 1 or type(history) is not int or history < 0:
        return 'budget invalid'
    try:
        raw = read_regular(data['ledger'], LEDGER_LIMIT)
        if not re.fullmatch(rb'(0|[1-9][0-9]*)\n', raw) or int(raw) < history:
            return 'ledger invalid or history mismatch'
        if int(raw) >= maximum:
            return 'budget exhausted'
    except (KeyError, TypeError, OSError, UnicodeError, ValueError):
        return 'ledger invalid'
    deps = data.get('dependencies')
    if not isinstance(deps, list) or not deps or not all(artifact(item) for item in deps):
        return 'dependencies invalid'
    cases = data.get('cases')
    if not isinstance(cases, dict) or not cases or not all(isinstance(k, str) and k.strip() and isinstance(v, list) and v and all(artifact(item) for item in v) for k, v in cases.items()):
        return 'cases invalid'
    return 'checks consistent; evidence unverified'


def main():
    try:
        result = checks(json.loads(read_regular(sys.argv[1], INPUT_LIMIT).decode('utf-8')))
    except (IndexError, OSError, ValueError, UnicodeError, RecursionError):
        result = 'invalid input'
    print('BLOCKED: ' + result + '; shared controller and candidate binding unavailable; UAT NOT RUN')
    return 1


if __name__ == '__main__':
    sys.exit(main())
