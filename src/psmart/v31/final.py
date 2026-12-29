"""Revalidate development choices and seal four runs before the only test registration."""
import argparse
import hashlib
from importlib import import_module
import json
import math
from pathlib import Path
import random
import statistics

from . import gate, metrics, study
from .development import check_order, row_ids, verify_training
from .evidence import (ARMS, DATA, LOCK, NAMES, OLD, REGISTRY, SEAL, atomic, by_key,
                       check, hashes, key, locked, plan, read, record, sha, start, verify)
from .. import run_detector_comparison as cli
from ..policenta_detector_data import CLASS_NAMES_V3 as CLASSES

PLAN_HASH = 'ef03934ccd89cca3b3238de19ed1df0750f16b80f5ee2ac3eefc4f56536eb6dc'


def verify_choice(reg, selections):
    """Recompute the preregistered decision using validation only."""
    base = selections[key('E0')]
    passed = [a for a in ARMS if study.qualifies(selections[key(a)], base)]
    check(read(reg/'combination.json') == dict(components=passed,run=len(passed)>=2), 'Changed combination')
    options = list(passed)
    if len(passed) >= 2 and study.qualifies(selections[key('E7')], base):
        options.append('E7')
    winner = max(options or ARMS, key=lambda a: study.rank(selections[key(a)]))
    screen = read(reg/'screen.json')
    check(screen['qualified']==options and screen['candidate']==winner, 'Changed screening')
    pairs = []
    for seed in (42,43,44):
        b, s = (selections[key(a, seed=seed)] for a in ('E0', winner))
        ref_ap, new_ap = study.rank(b)[0], study.rank(s)[0]
        ref_n, new_n = study.narrow(b), study.narrow(s)
        pairs.append(dict(seed=seed,base_ap=ref_ap,candidate_ap=new_ap,delta_ap=new_ap-ref_ap,
                          base_narrow=ref_n,candidate_narrow=new_n,delta_narrow=new_n-ref_n))
    use = study.adopt([r['delta_ap'] for r in pairs],[r['delta_narrow'] for r in pairs])
    arm = winner if use else 'E0'
    choice = read(reg/'choice.json')
    stats = {k:dict(mean=statistics.mean(p[k] for p in pairs),stdev=statistics.stdev(p[k] for p in pairs))
             for k in pairs[0] if k!='seed'}
    check(choice==dict(candidate=winner,arm=arm,pairs=pairs,statistics=stats,adopt=use), 'Changed seed decision')
    check(read(reg/'transfer.json')==dict(arm=arm,seed=42,models=list(NAMES),matched=True), 'Transfer not complete')
    for candidate in {arm,'E0'}:
        for name in NAMES:
            study.same_input(selections[key(candidate)],selections[key(candidate,name)])
    return arm


def verify_run(root, report, rows, label):
    run, item = by_key(root, label)
    cfg = read(run/'configuration.json')
    name, arm = cfg['name'], cfg['arm']
    changes = (read(root/REGISTRY/'combination.json')['components'] if arm=='E7'
               else [] if arm=='E0' else [arm])
    check(arm in ('E0', *ARMS, 'E7') and cfg['purpose']=='train' and not cfg['test_used'],
          'Unexpected registration')
    expected = dict(epochs_requested=30, batch=4, patience=15, dataset=DATA.as_posix(),
                    manifest_sha256=report['manifest_sha256'],ignore_regions_sha256=report['ignore_regions_sha256'],
                    precision='fp32', class_names=list(CLASSES), policy='C' if 'E1' in changes else 'D',
                    input_sizes={name:cli.MODELS[name][2]}, changes=changes,
                    development_ids={k:row_ids(rs) for k,rs in rows.items()},
                    pretrained={name:report['pretrained'][name]})
    check(all(cfg[k]==v for k,v in expected.items()), 'Training protocol differs for '+label)
    verify(root,cfg['implementation'])
    t = item['training']
    check(t['changes']==changes and t['seed']==cfg['seed'] and t['policy']==cfg['policy'],
          'Training recipe mismatch')
    check(read(run/'validation_results.json')=={name:item}, 'Invalid result pointer')
    verify_training(t,run/name,rows,False)
    val = rows['val']
    path = run/name/'validation_predictions.json'
    check(sha(path)==item['validation_predictions_sha256'], 'Validation file mismatch')
    preds = read(path)
    check_order(val,preds)
    threshold, score = metrics.select_threshold(val,preds)
    check(item['threshold']==threshold and item['metrics']==score and item['g1_budget']==metrics.budget(val,preds),
          'Different operating point or validation score')
    training = read(run/name/'train_evaluation.json')
    check(training['images']==612 and not training['augmentation'] and training['threshold']==threshold
          and training['checkpoint_sha256']==item['checkpoint_sha256']
          and training['prediction_sha256']==sha(run/name/'train_predictions.json'), 'Invalid training diagnostic')
    return run, item


def state_digest(db, name, ckpt):
    """Hash inference tensors, including persistent buffers, independent of ZIP/timestamp metadata."""
    import torch
    if name=='ssdlite':
        from ..train_ssdlite import _load_inference_model
        model = _load_inference_model(db,ckpt,'cpu',320,class_names=CLASSES)[1]
    else:
        from ..train_yolo import _load_detector
        model = _load_detector(db,ckpt,CLASSES)[2].model
        check(bool(model.end2end)==(name=='yolo26n'), 'Wrong detector head')
    state = model.state_dict()
    h = hashlib.sha256()
    for k,t in sorted(state.items()):
        h.update(json.dumps([k,list(t.shape),str(t.dtype)]).encode())
        h.update(t.detach().cpu().contiguous().reshape(-1).view(torch.uint8).numpy().tobytes())
    return dict(tensors=len(state),sha256=h.hexdigest())


def equivalence(root, name, run, sel):
    from .. import v3_protocol as old
    old_run = old.registered(root, 'main_'+name)
    ref = old.verify_seal(root,old_run)['models'][name]
    old_sel = read(old_run/name/'selection.json')
    original = old_run/old_sel['checkpoint']
    check(sha(original)==ref['checkpoint_sha256'], 'V3 checkpoint altered')
    a = state_digest(root/DATA,name,original)
    b = state_digest(root/DATA,name,run/sel['checkpoint'])
    common = all(sel[k]==old_sel[k] for k in ('metrics','threshold','validation_images'))
    same = read(old_run/name/'validation_predictions.json')==read(run/name/'validation_predictions.json')
    return dict(previous_run=old_run.relative_to(root).as_posix(), previous_checkpoint=sha(original),
                v3_state=a,v31_state=b,identical_validation=common and same,
                reuse=common and same and a==b)


def build_seal(root):
    reg = root/REGISTRY
    check(sha(reg/'plan.json')==PLAN_HASH, 'Plan digest differs')
    plan(root)
    report = locked(root)
    rows = {s:cli.comparison_rows(root/DATA,s) for s in ('train','val')}
    rows['train'] = [r for r in rows['train'] if not r['ignore_full_image']]
    files = [reg/(x+'.json') for x in ('plan','combination','screen','choice','transfer','control')]
    files += [Path(__file__).resolve(),root/DATA/'lock.json',root/DATA/'splits.json',root/OLD/'pretest_seal.json']
    selections, runs = {}, {}
    check((reg/'transfer.json').is_file(),'Wait for all four final runs before sealing')
    for p in sorted(reg.glob('*.json')):
        if p.name.startswith('E'):
            print('Verify',p.stem,flush=True)
            run, s = verify_run(root, report, rows, p.stem)
            runs[p.stem],selections[p.stem] = run, s
            files.extend([p,run/'complete.json'])
    arm = verify_choice(reg, selections)
    models = {}
    for name in NAMES:
        label = key(arm,name)
        run,sel = runs[label],selections[label]
        files.extend([run/'configuration.json',run/name/'selection.json',run/sel['checkpoint']])
        models[name] = dict(label=label,run=run.relative_to(root).as_posix(),
                            checkpoint=sel['checkpoint'],checkpoint_sha256=sel['checkpoint_sha256'],
                            metrics=sel['metrics'],threshold=sel['threshold'],size=cli.MODELS[name][2],
                            evidence=equivalence(root,name,run,sel))
    chosen = max(NAMES,key=lambda n:study.rank(selections[key(arm,n)]))
    ids = read(root/DATA/'splits.json')['test']
    doc = dict(lock_sha256=LOCK,arm=arm,models=models,default_model=chosen,test_ids=ids,
               seed=42,dataset=DATA.as_posix(),hashes=hashes(root,files),class_names=list(CLASSES),
               protocol='V3.1 FP32 native backend, same locked V3 evaluator matching and original pixels. '
                        'Threshold fixed per model by validation micro F1 at IoU .50. AP before filtering. '
                        'Use attested V3 result only for identical inference state, threshold and validation outputs.',
               report='Separate historical test, transfer on validation, paired seed comparison, G1 alerts and latency')
    gate.validate_seal(doc,ids)
    return doc


def seal(root):
    reg = root/REGISTRY
    if not (reg/'pretest_seal.json').exists():
        check(not list(reg.glob('attempt_*.json')) and not list(reg.glob('scored_*.json')),
              'Holdout attempt without a seal')
    doc = build_seal(root)
    record(reg/'pretest_seal.json',doc)
    record(reg/'seal_digest.json',{'sha256':sha(reg/'pretest_seal.json')})
    print('Sealed',doc['arm'],doc['default_model'],sha(reg/'pretest_seal.json'),flush=True)
    print('Reuse evidence:', {n:m['evidence']['reuse'] for n,m in doc['models'].items()},flush=True)

def verified(root):
    reg = root/REGISTRY
    check(sha(reg/'plan.json')==PLAN_HASH and read(reg/'seal_digest.json')['sha256']==sha(reg/'pretest_seal.json'),
          'Plan or seal digest mismatch')
    plan(root)
    ids = read(root/DATA/'splits.json')['test']
    doc = gate.verify_seal(root, ids)
    check(doc['arm']==read(reg/'choice.json')['arm'] and doc['arm']!='smoke' and doc['seed']==42
          and doc['default_model']==max(NAMES,key=lambda n:study.rank(doc['models'][n])),
          'Registration no longer matches validation')
    return doc


def reference_result(root, name, spec, ids):
    from .. import v3_protocol as old
    info = spec['evidence']
    original = root/info['previous_run']
    check(info['v3_state']==info['v31_state'] and info['identical_validation'], 'No equivalent detector')
    old.verify_seal(root, original)
    attempt = read(root/OLD/f'attempt_{name}.json')
    check(attempt==dict(run=info['previous_run'],pretest_sha256=SEAL), 'Different V3 attempt')
    refs = read(root/OLD/f'scored_{name}.json')
    verify(root,refs)
    path = original/'test/results.json'
    preds = original/'test'/(name+'_predictions.json')
    check(hashes(root,[path,preds])==refs, 'Unregistered old evidence')
    previous = read(path)
    check(previous['lock_sha256']==LOCK and previous['image_ids']==ids and
          row_ids(read(preds))==ids and previous['class_names']==list(CLASSES),'Different V3 data')
    item = previous['models'][name]
    check(item['threshold']==spec['threshold'] and item['checkpoint_sha256']==info['previous_checkpoint'],
          'Different V3 operating point')
    return dict(metrics=item['metrics'], origin='verified_v3', evidence=refs)


def run_test(root):
    reg = root/REGISTRY
    doc = verified(root)
    check(doc==build_seal(root),'Recomputed seal differs')
    import torch
    check(torch.cuda.is_available() and torch.cuda.get_device_name(0) == read(reg/'environment.json')['device'], 'Wrong GPU')
    ids = doc['test_ids']
    for name,spec in doc['models'].items():
        output = reg/f'scored_{name}.json'
        attempt = reg/f'attempt_{name}.json'
        capture = reg/f'prediction_{name}.json'
        if attempt.exists():
            gate.verify_attempt(reg,name,doc)
            if output.exists():
                verify_score(root,name,doc)
                print(name,'verified prior registration, no inference')
                continue
            check(capture.exists() or spec['evidence']['reuse'], 'Interrupted before recording test evidence')
            fresh=False
        else:
            check(not capture.exists(), 'Orphan test predictions')
            gate.reserve(reg,name,doc,ids)
            fresh=True
        sig = dict(model=name, threshold=spec['threshold'],checkpoint_sha256=spec['checkpoint_sha256'],
                   seal_sha256=sha(reg/'pretest_seal.json'),lock_sha256=LOCK)
        if spec['evidence']['reuse']:
            result = reference_result(root,name,spec,ids)
        else:
            rows=cli.comparison_rows(root/DATA,'test')
            check(row_ids(rows)==ids, 'Test order changed')
            if fresh:
                module,_,size,device=cli.MODELS[name]
                backend=import_module('src.psmart.'+module)
                raw=backend.predict(root/DATA,rows,root/spec['run']/spec['checkpoint'],
                                    device=device,image_size=size,class_names=CLASSES)
                check_order(rows,raw)
                atomic(capture,dict(**sig,predictions=raw,raw_digest=raw_digest(raw)))
                cli.release_cuda()
            snapshot=read(capture)
            check(all(snapshot[k]==v for k,v in sig.items()) and
                  raw_digest(snapshot['predictions'])==snapshot['raw_digest'], 'Invalid test snapshot')
            check_order(rows,snapshot['predictions'])
            score=metrics.evaluate(rows,snapshot['predictions'],threshold=spec['threshold'])
            result=dict(metrics=score, origin='v31', evidence=hashes(root,[capture]))
        check(result['metrics']['support']==533 and result['metrics']['evaluated_images']==106,
              'Test support changed')
        atomic(output,dict(**sig,**result))
        print(name,result['origin'],result['metrics']['map50_95'],flush=True)
    record(reg/'results_lock.json', hashes(root,[reg/f'{part}_{n}.json' for n in NAMES
                                               for part in ('scored','attempt')]))


def raw_digest(preds):
    return hashlib.sha256(json.dumps(preds,sort_keys=True,allow_nan=False).encode()).hexdigest()


def verify_score(root,name,doc):
    reg = root/REGISTRY
    spec = doc['models'][name]
    gate.verify_attempt(reg,name,doc)
    item = read(reg/f'scored_{name}.json')
    verify(root,item['evidence'])
    check(item['model']==name and item['checkpoint_sha256']==spec['checkpoint_sha256'] and
          item['threshold']==spec['threshold'] and item['lock_sha256']==LOCK and
          item['seal_sha256']==sha(reg/'pretest_seal.json'), 'Score not tied to checkpoint')
    if spec['evidence']['reuse']:
        data=reference_result(root,name,spec,doc['test_ids'])
        check(all(item[k]==v for k,v in data.items()),'Changed V3 score')
    else:
        capture=reg/f'prediction_{name}.json'
        check(item['origin']=='v31' and item['evidence']==hashes(root,[capture]),'Missing test trace')
    return item


def timing(root):
    reg=root/REGISTRY
    doc=verified(root)
    verify(root,read(reg/'results_lock.json'))
    rows=random.Random(42).sample(cli.comparison_rows(root/DATA,'val'),40)
    for name,item in doc['models'].items():
        verify_score(root,name,doc)
        dest=reg/f'timed_{name}.json'
        if dest.exists():
            data=read(dest)
            check(data['checkpoint_sha256']==item['checkpoint_sha256'] and
                  row_ids(data['samples'])==row_ids(rows) and data['threshold']==item['threshold'],
                  'Mismatched latency run')
            continue
        module,_,size,device=cli.MODELS[name]
        backend=import_module('src.psmart.'+module)
        samples=backend.benchmark(root/DATA,rows,root/item['run']/item['checkpoint'],
                                  device=device,image_size=size,threshold=item['threshold'],class_names=CLASSES)
        check_order(rows,samples)
        timings={}
        for field in ('model_ms','end_to_end_ms'):
            values=[x[field] for x in samples]
            check(all(math.isfinite(x) and x>0 for x in values),'Invalid latency')
            q=statistics.quantiles(values,n=20,method='inclusive')
            timings[field]=dict(median=statistics.median(values),p90=q[17],p95=q[18])
        atomic(dest,dict(checkpoint_sha256=item['checkpoint_sha256'],threshold=item['threshold'],
                         samples=samples,split='val',seed=42,precision='fp32',batch=1,
                         warmup='first 5 repeated twice',cuda_sync=True,**timings))
        cli.release_cuda()
        print(name,timings,flush=True)
    record(reg/'timing_lock.json',hashes(root,[reg/f'timed_{name}.json' for name in NAMES]))


def main():
    root=start()
    import msvcrt
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('stage', choices=('seal','test','timing','verify'))
    args=parser.parse_args()
    with (root/REGISTRY/'gpu.lock').open('a+b') as f:
        f.seek(0)
        msvcrt.locking(f.fileno(),msvcrt.LK_NBLCK,1)
        if args.stage=='verify':
            doc=verified(root)
            check(doc==build_seal(root),'Changed final decision')
            for filename in ('results_lock.json','timing_lock.json'):
                verify(root,read(root/REGISTRY/filename))
            for name in NAMES:
                verify_score(root,name,doc)
            print('Verified four sealed registrations and benchmark records')
        else:
            {'seal':seal,'test':run_test,'timing':timing}[args.stage](root)


if __name__=='__main__':
    main()
