"""Preregister, run and verify development comparisons without opening test."""
import os
import shutil
import statistics
import subprocess
import sys
import time

from .evidence import (ARMS, LOCK, NAMES, OLD, REGISTRY, SEAL, atomic, by_key, check,
                       environment, hashes, key, locked, plan, read, record, sha, sources, verify)
from .development import implementation_files


def preregister(root):
    reg = root / REGISTRY
    if (reg / 'plan.json').exists():
        return plan(root)
    environment(root)
    locked(root)
    files = [reg / n for n in ('regression.json','initial_suite.log','training_suite.log')]
    for f in files[1:]:
        check(f.read_text(encoding='utf8').strip().endswith('OK'), 'Tests are not green')
    smoke, minutes, disk = {}, {}, {}
    for name in NAMES:
        label = key('smoke',name)
        run, s = by_key(root, label)
        check(read(run / 'configuration.json')['implementation'] == implementation_files(root),
              'Stale smoke run')
        t = s['training']
        smoke[name] = dict(seconds=t['fit_wall_seconds'], peak_vram=t['peak_vram_bytes'],
                           updates=t['gradient_checks'], groups=t['optimizer_groups'])
        files.extend([reg / (label+'.json'), run/'complete.json'])
        v3 = root / read(root / OLD / ('main_'+name+'.json'))['run']
        minutes[name] = read(v3 / name / 'selection.json')['training']['fit_wall_seconds']/60
        disk[name] = sum(p.stat().st_size for p in v3.rglob('*') if p.is_file())
    estimates = [dict(runs=n+k*3, fit_minutes=minutes['yolo11n']*n + k*sum(minutes[x] for x in NAMES if x!='yolo11n'),
                      bytes=disk['yolo11n']*n+k*sum(disk[x] for x in NAMES if x!='yolo11n'))
                 for n,k in ((12,1),(13,2))]
    free = shutil.disk_usage(root).free
    check(free > estimates[-1]['bytes']*2, 'Insufficient disk space')
    doc = dict(version='training-v3.1', lock_sha256=LOCK, old_seal=SEAL,
        hashes={**sources(root), **hashes(root,files)}, smoke=smoke, reference_fit_minutes=minutes,
        estimates=estimates, free_bytes=free, resource_limits=dict(gpus=1,parallel=1,minimum_free_gib=5,
            device='cuda:0', precision='FP32',workers=0, batch=4, accumulation=1, patience=15,
            max_epochs=30, draws=612, updates_per_epoch=153, max_updates=4590),
        inputs=dict(ssdlite=320,yolo11n=640,yolo11s=640,yolo26n=640),
        initialization='official pretrained SHA-256, from scratch per detector/arm/seed',
        order=['E0',*ARMS,'E7'], smoke_seed=42, paired_seeds=[42,43,44], main_seed=42, models=list(NAMES),
        E0=dict(policy='D',optimizer='AdamW', yolo_lr=.001, yolo_decay=.0005,ssd_lr=.0001,ssd_decay=.01,
                yolo_schedule='linear',ssd_schedule='fixed',warmup=0, lrf=.01),
        E1='C, one draw per eligible image, same light transform',
        E2a='3 epoch linear warmup from zero, including bias. AdamW betas untouched, accumulation 1',
        E2b='cosine multiplier to .01 with existing native base LR',
        E3='retry rejected affine at 0.5, then 0.25 strength, then identity, max clip .10',
        E4='multiply positive weight decay groups by two',E5='positive G2 classification term x1.5',
        E6='scale >=1 when a supervised short edge is below 32px projected to 640',
        E7='combine all eligible single arms if at least two eligible',
        operating='max micro F1 validation IoU .50, tie higher threshold. AP before confidence cutoff',
        rank=['validation map50_95', 'narrow G1 recall', 'fewer G1 false alerts', 'registered order'],
        budget='max recall G1 at <=184 validation FP, tie narrow recall, fewer FP, higher threshold',
        screen='strict AP gain vs E0 and no drop in budget narrow recall. If none, verify best single',
        adopt='paired mean AP gain, >=2 of 3 positive, mean narrow recall at budget not lower',
        sensitivity='5 validation group folds, rescore fixed outputs only',
        control='stop for investigation if seed42 E0 input history differs or validation AP drift >0.005 absolute',
        test='only four sealed seed 42 checkpoints after development with fixed thresholds, one pass, reuse identical verified V3',
        timing='validation 40 sampled seed42, batch 1, first 5 twice warmup, CUDA sync, median and inclusive p95',
        analysis='paired validation ablations, transfer, FP/FN categories, historical test comparison; no test tuning')
    atomic(reg/'plan.json',doc)
    print('Preregistered',sha(reg/'plan.json'),estimates,flush=True)
    return doc


def launch(root, arm, name='yolo11n', seed=42):
    reg = root / REGISTRY
    label = key(arm,name,seed)
    if (reg/(label+'.json')).exists():
        return by_key(root,label)
    check(shutil.disk_usage(root).free > 5*1024**3, 'Low disk space')
    path = reg / (label+'_'+str(time.time_ns())+'.log')
    command = [sys.executable,'-B','-X','utf8','-u','-m','src.psmart.v31.development',arm,name,str(seed)]
    print('Starting',label,path.name,flush=True)
    with path.open('xb') as f:
        status = subprocess.call(command,cwd=root,stdout=f,stderr=subprocess.STDOUT)
    if status:
        print(path.read_text(encoding='utf8',errors='replace')[-1800:],flush=True)
        raise RuntimeError('Failure in '+label+' see '+str(path))
    run, s = by_key(root,label)
    print('Completed',label,s['metrics']['map50_95'],s['metrics']['f1'],flush=True)
    return run,s


def control(root):
    reg = root / REGISTRY
    plan(root)
    run, s = launch(root,'E0')
    old = root / read(root/OLD/'main_yolo11n.json')['run'] / 'yolo11n'
    ref = read(old/'selection.json')
    t = s['training']
    check(t['policy_history'] == ref['training']['policy_history'], 'Changed E0 policy')
    for f in (old/'policy').glob('epoch-*.json'):
        check(read(f) == read(run/'yolo11n/policy'/f.name), 'Changed E0 draws: '+f.name)
    drift = s['metrics']['map50_95']-ref['metrics']['map50_95']
    check(abs(drift) <= .005,'Investigate E0 validation difference')
    duration = read(run/'complete.json')['wall_seconds']
    remaining = [round(((n-1)*duration/60 + k*sum(read(reg/'plan.json')['reference_fit_minutes'][x]
                  for x in NAMES if x!='yolo11n'))/60,2) for n,k in ((12,1),(13,2))]
    record(reg/'control.json',dict(drift=drift, elapsed=duration, estimated_hours_remaining=remaining,
                                  run=run.relative_to(root).as_posix(), epoch_draws_verified=True))
    print('Control AP delta',drift,'remaining hours',remaining,flush=True)


def rank(s):
    m = s['metrics']
    return m['map50_95'], m['g1_narrow']['recall'], -m['g1_false_alerts']


def narrow(s):
    return s['g1_budget']['g1_narrow']['recall']


def qualifies(s, base):
    return rank(s)[0] > rank(base)[0] and narrow(s) >= narrow(base)


def same_input(a,b):
    for k in ('policy_history','input_history'):
        x,y = a['training'][k],b['training'][k]
        common = min(len(x),len(y))
        check(common and x[:common] == y[:common], 'Mismatched synchronized '+k)


def adopt(ap, narrow_gain):
    return (len(ap)==len(narrow_gain)==3 and sum(v>0 for v in ap)>=2 and
            statistics.mean(ap)>0 and statistics.mean(narrow_gain)>=-1e-15)


def develop(root):
    reg = root / REGISTRY
    control(root)
    base = by_key(root,key('E0'))[1]
    singles = {}
    for arm in ARMS:
        _,s = launch(root,arm)
        if arm not in ('E1','E3','E6'):
            same_input(base,s)
        singles[arm] = s
    passed = [a for a,s in singles.items() if qualifies(s,base)]
    record(reg/'combination.json',dict(components=passed,run=len(passed)>=2))
    candidates = list(passed)
    if len(passed)>=2:
        _,s = launch(root,'E7')
        singles['E7'] = s
        if qualifies(s,base):
            candidates.append('E7')
    winner = max(candidates or list(ARMS),key=lambda a:rank(singles[a]))
    record(reg/'screen.json',dict(qualified=candidates, candidate=winner,
           ranking={a:list(rank(s))+[narrow(s)] for a,s in singles.items()}))
    pairs=[]
    for seed in (42,43,44):
        _,b=launch(root,'E0',seed=seed)
        _,s=launch(root,winner,seed=seed)
        if not set(s['training']['changes']).intersection(('E1','E3','E6')):
            same_input(b,s)
        pairs.append(dict(seed=seed,base_ap=rank(b)[0],candidate_ap=rank(s)[0],
                          delta_ap=rank(s)[0]-rank(b)[0],base_narrow=narrow(b),
                          candidate_narrow=narrow(s),delta_narrow=narrow(s)-narrow(b)))
    use = adopt([p['delta_ap'] for p in pairs],[p['delta_narrow'] for p in pairs])
    chosen = winner if use else 'E0'
    stats = {k:dict(mean=statistics.mean(p[k] for p in pairs),stdev=statistics.stdev(p[k] for p in pairs))
             for k in pairs[0] if k!='seed'}
    record(reg/'choice.json',dict(candidate=winner,arm=chosen,pairs=pairs,statistics=stats,adopt=use))
    print('Final common recipe:',chosen,flush=True)
    for arm in dict.fromkeys(('E0',chosen)):
        ref = by_key(root,key(arm))[1]
        for name in NAMES:
            run,sel = launch(root,arm,name)
            same_input(ref,sel)
            check(sel['training']['changes']==ref['training']['changes'],'Configuration mismatch')
            for h in sel['training']['policy_history'][:ref['training']['epochs_completed']]:
                f = 'epoch-%03d.json' % h['epoch']
                other = root/read(reg/(key(arm)+'.json'))['run']/'yolo11n/policy'/f
                check(read(run/name/'policy'/f)==read(other),'Different transforms')
    record(reg/'transfer.json',dict(arm=chosen,seed=42,models=list(NAMES),matched=True))
