"""One subprocess per arm. Train only from the original pretrained detector."""
import math
import json
from importlib import import_module
from time import perf_counter
import tempfile

from .evidence import (ARMS, DATA, LOCK, NAMES, REGISTRY, atomic, by_key, check, environment,
                       hashes, key, locked, plan, read, record, sha, start, verify)
from .. import run_detector_comparison as cli


def row_ids(rows):
    return [r['image_id'] for r in rows]


def check_order(rows, pred):
    check(row_ids(rows) == row_ids(pred) and len(set(row_ids(rows))) == len(rows),
          'Predictions must cover every input exactly once and in order')


def implementation_files(root):
    base = root / 'src/psmart/v31'
    return hashes(root, [base / (x + '.py') for x in ('engine', 'development', 'metrics', 'evidence')])


def regress(root):
    from .metrics import regression
    report = regression(root)
    record(root / REGISTRY / 'regression.json', dict(metrics_sha256=sha(root / 'src/psmart/v31/metrics.py'),
                                                      validation=report))
    print('Verified all four V3 validation scores', flush=True)


def verify_training(tr, directory, splits, smoke):
    updates = tr.get('optimizer_steps', tr.get('optimizer_updates'))
    epochs = tr['epochs_completed']
    check(updates == tr['gradient_checks'] > 0 and tr['peak_vram_bytes'] > 0, 'Missing updates or VRAM')
    check(updates == sum(h['optimizer_steps'] for h in tr['policy_history']), 'Mismatch in optimizer steps')
    check(len(tr['input_history']) == len(tr['policy_history']) == epochs, 'Incomplete epoch history')
    path = directory / 'optimizer.jsonl'
    check(tr['optimizer_trace_sha256'] == sha(path), 'Optimizer log mismatch')
    trace = [json.loads(line) for line in path.read_text(encoding='utf8').splitlines()]
    check(len(trace) == updates and all(math.isfinite(x['grad_norm']) and
          all(math.isfinite(v) and v >= 0 for v in x['lr']) for x in trace), 'Invalid gradient or LR')
    if not smoke:
        check(epochs <= 30 and updates == 153 * epochs and len(splits['train']) == 612, 'Update budget')
        check(all(h['samples'] == 612 and not h['fully_ignored_batches_skipped']
                  for h in tr['policy_history']), 'Skipped or altered training batches')


def run_one(root, arm, name, seed):
    from . import engine, metrics
    reg = root / REGISTRY
    label = key(arm, name, seed)
    smoke = arm == 'smoke'
    proof = read(reg / 'regression.json')
    check(proof['metrics_sha256'] == sha(root / 'src/psmart/v31/metrics.py'), 'Repeat regression')
    if not smoke:
        plan(root)
    if (reg / (label + '.json')).exists():
        run, _ = by_key(root, label)
        verify(root, read(run / 'configuration.json')['implementation'])
        print('Verified existing', label)
        return
    env = environment(root)
    import torch
    check(torch.cuda.is_available() and torch.cuda.get_device_name(0) == env["device"], "GPU changed")
    torch.cuda.init()
    report = locked(root)
    dataset = root / DATA
    components = [] if arm in ('smoke', 'E0') else [arm]
    if arm == 'E7':
        components = read(reg / 'combination.json')['components']
        check(len(components) >= 2 and all(x in ARMS for x in components), 'Invalid E7')
    module, _, size, device = cli.MODELS[name]
    backend = import_module('src.psmart.' + module)
    weights_info = report['pretrained'][name]
    weights = root / 'models/pretrained' / weights_info['file']
    check(sha(weights) == weights_info['sha256'], 'Pretrained file changed')
    splits = {s: cli.comparison_rows(dataset, s) for s in ('train', 'val')}
    if smoke:
        splits = {s: cli.smoke_rows(rows, seed) for s, rows in splits.items()}
    else:
        splits['train'] = [r for r in splits['train'] if not r['ignore_full_image']]
    epochs = 1 if smoke else 30
    spec = dict(label=label, arm=arm, name=name, changes=components, seed=seed,
                dataset=DATA.as_posix(), lock_sha256=LOCK, manifest_sha256=report['manifest_sha256'],
                ignore_regions_sha256=report['ignore_regions_sha256'], class_names=report['class_names'],
                precision='fp32', test_used=False, purpose='smoke' if smoke else 'train',
                input_sizes={name: size}, policy=engine.policy_for(components),
                pretrained={name: weights_info}, implementation=implementation_files(root),
                plan_sha256=None if smoke else sha(reg / 'plan.json'), epochs_requested=epochs,
                development_ids={s: row_ids(rs) for s, rs in splits.items()}, batch=4, patience=15)
    run = type(root)(tempfile.mkdtemp(prefix='v31_' + label + '_', dir=root / 'outputs/train'))
    print('Run directory:', run, flush=True)
    atomic(run / 'configuration.json', spec)
    output = run / name
    output.mkdir()
    classes = cli.class_options(report)
    started = perf_counter()
    checkpoint, training = engine.train(root, dataset, splits, weights, output, name=name,
        changes=tuple(components), epochs=epochs, batch=4, seed=seed, device=device,
        patience=15, image_size=size, **classes)
    training['fit_wall_seconds'] = perf_counter() - started
    verify_training(training, output, splits, smoke)
    checkpoint_sha = sha(checkpoint)
    opts = dict(device=device, image_size=size, **classes)
    val = splits['val']
    pred = backend.predict(dataset, val, checkpoint, **opts)
    check_order(val, pred)
    threshold, score = metrics.select_threshold(val, pred, **classes)
    check(math.isfinite(score['map50_95']) and 0 <= threshold <= 1, 'Nonfinite validation')
    atomic(output / 'validation_predictions.json', pred)
    selected = dict(checkpoint=checkpoint.relative_to(run).as_posix(), checkpoint_sha256=checkpoint_sha,
                    validation_images=len(val), threshold=threshold, metrics=score, training=training,
                    threshold_selection='Maximum micro F1 on validation at IoU 0.50',
                    validation_predictions_sha256=sha(output / 'validation_predictions.json'))
    if smoke:
        cli.sanity_overlay(dataset, val, pred, threshold, output)
    else:
        selected['g1_budget'] = metrics.budget(val, pred)
        selected['sensitivity'] = metrics.sensitivity(val, pred)
        selected['raw_metrics'] = metrics.evaluate(val, pred, threshold=0.001, **classes)
        rows = splits['train']
        raw = backend.predict(dataset, rows, checkpoint, **opts)
        check_order(rows, raw)
        train_score = metrics.evaluate(rows, raw, threshold=threshold, **classes)
        atomic(output / 'train_predictions.json', raw)
        train = dict(checkpoint_sha256=checkpoint_sha, metrics=train_score, threshold=threshold,
                     images=len(rows), augmentation=False, manifest_sha256=report['manifest_sha256'],
                     prediction_sha256=sha(output / 'train_predictions.json'))
        atomic(output / 'train_evaluation.json', train)
    cli.release_cuda()
    check(sha(checkpoint) == checkpoint_sha, 'Checkpoint changed during scoring')
    atomic(output / 'selection.json', selected)
    atomic(run / 'validation_results.json', {name: selected})
    verify(root, spec['implementation'])
    locked(root)
    files = [p for p in run.rglob('*') if p.is_file() and 'input' not in p.relative_to(run).parts]
    atomic(run / 'complete.json', dict(files=hashes(root, files), wall_seconds=perf_counter() - started))
    atomic(reg / (label + '.json'), dict(run=run.relative_to(root).as_posix(),
                                      sha256=sha(run / 'complete.json')))
    print('Finished', label, score['map50_95'], score['f1'], training['fit_wall_seconds'], flush=True)


if __name__ == '__main__':
    import sys
    project = start()
    if sys.argv[1:] == ['regression']:
        regress(project)
    else:
        run_one(project, sys.argv[1], sys.argv[2], int(sys.argv[3]))
