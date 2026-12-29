"""Fail closed on changed inputs and incomplete runs. Keep historical registries read only."""
import hashlib
import importlib.metadata as md
import json
import os
from pathlib import Path
import sys
from uuid import uuid4

from ..bootstrap import configure, project_path

REGISTRY = Path('outputs/experiments/policenta_v31_01')
OLD = Path('outputs/experiments/policenta_v3_01')
DATA = Path('data/processed/policenta_void_3class_v3')
LOCK = 'b4ebd0edea08afa3117ca7992d6f3fdd2c4e8fd9820664c3a2495b6066b0225b'
SEAL = '2094cdd290254417fc4667396c7ebb7ffc73f098b1a30a5cbf9eb04eb2d34704'
NAMES = ('ssdlite', 'yolo11n', 'yolo11s', 'yolo26n')
ARMS = ('E1', 'E2a', 'E2b', 'E3', 'E4', 'E5', 'E6')


def start():
    root = configure()
    os.environ.update(CUBLAS_WORKSPACE_CONFIG=':4096:8', YOLO_OFFLINE='true', YOLO_AUTOINSTALL='false')
    return root


def check(ok, message):
    if not ok:
        raise ValueError(message)


def sha(p):
    with p.open('rb') as f:
        return hashlib.file_digest(f, 'sha256').hexdigest()


def read(p):
    return json.loads(p.read_text(encoding='utf-8'))


def atomic(p, doc):
    """Publish a complete JSON once. No replacing an existing record, including on resume."""
    temp = p.with_name('.' + p.name + '.' + uuid4().hex + '.tmp')
    with temp.open('x', encoding='utf-8') as f:
        json.dump(doc, f, ensure_ascii=False, allow_nan=False, indent=2)
        f.flush()
        os.fsync(f.fileno())
    # Same-directory hard link provides an atomic create-if-absent, including on NTFS.
    os.link(temp, p)
    temp.unlink()


def record(p, doc):
    if p.exists():
        check(read(p) == doc, 'Conflicting registry entry ' + str(p))
    else:
        atomic(p, doc)


def hashes(root, files):
    return {p.relative_to(root).as_posix(): sha(p) for p in sorted(files)}


def verify(root, table):
    for rel, digest in table.items():
        check(sha(project_path(root, rel)) == digest, 'Changed evidence: ' + rel)


def environment(root):
    env = read(root / REGISTRY / 'environment.json')
    check(env['exe'] == sys.executable and env['python'] == sys.version, 'Changed interpreter')
    check(env['packages'] == {p.name: p.version for p in md.distributions()}, 'Changed dependencies')
    return env


def sources(root):
    base = root / 'src/psmart'
    # Include inherited training, loss, data verification, checkpoint readers and evaluator.
    files = [p for p in base.glob('*.py') if not p.name.startswith(('web_', 'plot_'))]
    files.extend((base / 'v31').glob('*.py'))
    files.extend((root / 'models/pretrained').glob('*.*'))
    files.extend([root / 'scripts/project-python.ps1', root / 'docs/PROMPT_POLICENTA_V31.md',
                  root / REGISTRY / 'environment.json', root / REGISTRY / 'preflight.json',
                  root / REGISTRY / 'loaders.json', root / REGISTRY / 'protected.json'])
    return hashes(root, files)


def locked(root):
    check(sha(root / DATA / 'lock.json') == LOCK and sha(root / OLD / 'pretest_seal.json') == SEAL,
          'Locked V3 data or protocol changed')
    from .. import v3_protocol as old
    old.verify_seal(root, old.registered(root, 'main_yolo11n'))
    from ..build_policenta_v3 import verify as verify_data
    verify_data(root, root / DATA)
    return read(root / REGISTRY / 'preflight.json')


def key(arm, name='yolo11n', seed=42):
    check(name in NAMES and arm in ('smoke', 'E0', 'E7', *ARMS) and seed in (42, 43, 44), 'Unknown run')
    return f'{arm}_{name}_{seed}'


def by_key(root, label):
    reg = root / REGISTRY
    ptr = read(reg / (label + '.json'))
    run = project_path(root / 'outputs/train', root / ptr['run'])
    check(run.name.startswith('v31_' + label + '_'), 'Not the registered V3.1 run')
    check(sha(run / 'complete.json') == ptr['sha256'], 'Changed completion record')
    receipt = read(run / 'complete.json')
    verify(root, receipt['files'])
    conf = read(run / 'configuration.json')
    check(conf['label'] == label == key(conf['arm'], conf['name'], conf['seed']), 'Run mismatch')
    check(conf['lock_sha256'] == LOCK, 'Dataset mismatch')
    if conf['arm'] != 'smoke':
        check(conf['plan_sha256'] == sha(reg / 'plan.json'), 'Run belongs to another plan')
    selection = read(run / conf['name'] / 'selection.json')
    check(sha(project_path(run, run / selection['checkpoint'])) == selection['checkpoint_sha256'],
          'Changed checkpoint')
    return run, selection


def plan(root):
    p = read(root / REGISTRY / 'plan.json')
    check(p['lock_sha256'] == LOCK and p['old_seal'] == SEAL, 'Wrong baseline')
    verify(root, p['hashes'])
    environment(root)
    return p
