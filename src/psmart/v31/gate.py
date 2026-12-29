"""Separate evidence gates for development and final evaluation."""
from .evidence import (NAMES, REGISTRY, LOCK, atomic, by_key, check, key, read, record, sha, verify)


def validate_seal(doc, ids):
    check(set(doc['models']) == set(NAMES) and doc['default_model'] in NAMES,
          'Missing final detector')
    check(doc['lock_sha256'] == LOCK and doc['test_ids'] == ids and len(set(ids)) == len(ids) == 112,
          'Invalid final set')
    for name, spec in doc['models'].items():
        check(spec['label'] == key(doc['arm'], name, 42) and spec['checkpoint_sha256']
              and 0 <= spec['threshold'] <= 1, 'Unregistered checkpoint')


def verify_seal(root, ids):
    reg = root / REGISTRY
    doc = read(reg / 'pretest_seal.json')
    validate_seal(doc, ids)
    verify(root, doc['hashes'])
    verify(root, read(reg / 'plan.json')['hashes'])
    for name, spec in doc['models'].items():
        run, sel = by_key(root, spec['label'])
        check(run == root / spec['run'] and all(sel[k] == spec[k] for k in
              ('checkpoint_sha256', 'checkpoint', 'threshold', 'metrics')), 'Changed validation choice')
    return doc


def reserve(reg, name, doc, ids):
    """No second attempt on an unverified test even after a crash."""
    validate_seal(doc, ids)
    check(name in NAMES and doc == read(reg / 'pretest_seal.json'), 'Test is not sealed')
    path = reg / ('attempt_' + name + '.json')
    if path.exists():
        raise FileExistsError('Test attempt already exists for ' + name)
    check(not (reg / ('scored_' + name + '.json')).exists(), 'Already scored')
    atomic(path, dict(seal=sha(reg / 'pretest_seal.json'), model=doc['models'][name]))


def verify_attempt(reg, name, doc):
    path = reg / ('attempt_' + name + '.json')
    check(read(path) == dict(seal=sha(reg / 'pretest_seal.json'), model=doc['models'][name]),
          'Unproven test reservation')
