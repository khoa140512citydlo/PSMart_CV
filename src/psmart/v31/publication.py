"""Generate checked, versioned evidence in a new directory after the four test receipts."""
import csv
import json
from pathlib import Path
import shutil
import tempfile
from collections import defaultdict
from statistics import mean

from .evidence import (ARMS,DATA,REGISTRY,NAMES,OLD,atomic,by_key,check,hashes,key,read,record,sha,start,verify)
from .final import verified, verify_score, CLASSES, cli

DEST = Path('deliverables/v31')


def axis(frame):
    """Class-blind matching at IoU .50, including unmatched predictions and labels."""
    base=frame['confusion_matrix']['true_by_predicted']
    cats=[frame['per_class'][name] for name in CLASSES]
    out=[row+[cats[i]['support']-sum(row)] for i,row in enumerate(base)]
    out.append([c['tp']+c['fp']-sum(row[i] for row in base) for i,c in enumerate(cats)]+[None])
    check(all(v is None or v>=0 for row in out for v in row) and
          sum(out[3][:3])==frame['localization']['fp'] and
          sum(row[3] for row in out[:3])==frame['localization']['fn'],'Matrix mismatch')
    return out


def lines(path):
    with path.open(encoding='utf8') as f:
        return [json.loads(line) for line in f]


def trace(root, folder, name, tr):
    rates=defaultdict(list)
    for row in lines(folder/'optimizer.jsonl'):
        check(len(set(row['lr']))==1, 'Different group rates; use group-specific display')
        rates[row['epoch']].append(row['lr'][0])
    ssd=name=='ssdlite'
    rows=lines(root/tr['history']) if ssd else tr['history']
    values=[]
    for i,row in enumerate(rows,1):
        check(i==row['epoch'] and len(rates[i])==153,'Missing per-epoch data')
        if ssd:
            train,val,ap=row['train']['loss'],row['val']['loss'],row['validation_map50_95']
        else:
            def loss(k):
                parts=[v for key,v in row.items() if key.startswith(k+'/') and key.endswith('_loss')]
                return sum(parts) if parts else None
            train,val,ap=loss('train'),loss('val'),row['metrics/mAP50-95(B)']
        values.append(dict(epoch=i,train_loss=train,val_loss=val,map50_95=ap,lr=rates[i][-1],
                           lr_first=rates[i][0],lr_mean=mean(rates[i])))
    check(len(values)==tr['epochs_completed'],'Incomplete history')
    return values


def analyze_validation(root, run, name, rows, sel):
    from ..v3_analysis import analyze
    from ..v3_size_analysis import breakdown
    out=run/name
    path=out/'v3_analysis'
    pred=read(out/'validation_predictions.json')
    if not path.exists():
        with tempfile.TemporaryDirectory(dir=out,prefix='val_analysis_') as d:
            analyze(root/DATA,rows,pred,sel['threshold'],Path(d),class_names=CLASSES)
            (Path(d)/'v3_analysis').rename(path)
    report=read(path/'analysis.json')
    verify(path,report['sha256'])
    # V3's error taxonomy gives a generic explanation for undefined precision.
    # Check every value and missing field, and verify V3.1's precise explanations separately.
    from .metrics import evaluate
    expected=evaluate(rows,pred,threshold=sel['threshold'])
    measured=dict(report['metrics'])
    old_reasons=measured.pop('unavailable_reasons')
    check(set(old_reasons)==set(expected['unavailable_reasons']) and
          expected==sel['metrics'] and report['threshold']==sel['threshold'] and
          measured=={k:v for k,v in expected.items() if k!='unavailable_reasons'},'Analysis point drift')
    for side in ('fp','fn'):
        check(sum(report['error_counts'][side].values())==sel['metrics'][side],'Error totals')
    sizes=breakdown(rows,pred,sel['threshold'],sel['metrics'])
    return report,sizes


def row_for(root,name,arm,seed,sources):
    label=key(arm,name,seed)
    run,sel=by_key(root,label)
    folder=run/name
    train=read(folder/'train_evaluation.json')
    t=sel['training']
    sources.update([root/REGISTRY/(label+'.json'),run/'complete.json',run/'configuration.json',
        run/'validation_results.json', folder/'selection.json',folder/'train_evaluation.json',
        folder/'validation_predictions.json',folder/'optimizer.jsonl'])
    sources.add(root/t['history'] if name=='ssdlite' else Path(t['history_path']))
    history=trace(root,folder,name,t)
    h=t['policy_history']
    processed=t['input_history']
    metadata=dict(arm=arm,name=name,seed=seed,threshold=sel['threshold'],
        train=train['metrics'],validation=sel['metrics'],budget=sel['g1_budget'],best_epoch=t['best_epoch'],
        epochs=t['epochs_completed'],minutes=t['fit_wall_seconds']/60,vram_mib=t['peak_vram_bytes']/2**20,
        checkpoint_mib=(run/sel['checkpoint']).stat().st_size/2**20,updates=t['gradient_checks'],
        history=history,raw_metrics=sel['raw_metrics'],folds=sel['sensitivity']['pooled'],
        unique_images=mean(x['unique_images'] for x in h),unique_groups=mean(x['unique_groups'] for x in h),
        samples=sum(x['samples'] for x in h),rejected=sum(x['rejected_transforms'] for x in h),
        g2_draws=sum(x['g2_draws'] for x in processed),g2_rejected=sum(x['g2_rejected'] for x in processed),
        group_draws=[sum(x['boxes_per_class'][j] for x in h) for j in range(3)],
        bands=t['transformed_short_side_bands_px640'],
        bands_by_class=[[sum(x['bands_by_class'][j][k] for x in processed) for k in range(4)] for j in range(3)])
    return metadata


def material(root,doc,dest):
    reg=root/REGISTRY
    sources={reg/(x+'.json') for x in ('choice','screen','combination','pretest_seal','results_lock',
            'timing_lock','plan','seal_digest','replayed_e4','transfer','regression')}
    sources.update([Path(__file__).resolve(), Path(__file__).with_name('charts.py')])
    for file in ('results_lock.json','timing_lock.json'):
        verify(root,read(reg/file))
    study={k:read(reg/(k+'.json')) for k in ('choice','screen','combination')}
    study.update(arm=doc['arm'],training_version='V3.1',default_model=doc['default_model'],
                 class_names=list(CLASSES),seed=42,ablations={},models={},paired=[],baseline='E0')
    for a in ['E0',*ARMS]+(['E7'] if study['combination']['run'] else []):
        study['ablations'][a]=row_for(root,'yolo11n',a,42,sources)
    for seed in [42,43,44]:
        for a in ('E0',study['choice']['candidate']):
            study['paired'].append(row_for(root,'yolo11n',a,seed,sources))
    val=cli.comparison_rows(root/DATA,'val')
    for name,info in doc['models'].items():
        run,sel=by_key(root,info['label'])
        s=verify_score(root,name,doc)
        old_run=root/info['evidence']['previous_run']
        old_scores=read(root/OLD/f'scored_{name}.json')
        verify(root,old_scores)
        path=old_run/'test/results.json'
        check(old_scores[path.relative_to(root).as_posix()]==sha(path),'Old score mismatch')
        old=read(path)['models'][name]
        check(old['checkpoint_sha256']==info['evidence']['previous_checkpoint'],'Different V3 checkpoint')
        report,sizes=analyze_validation(root,run,name,val,sel)
        analysis=run/name/'v3_analysis'
        shutil.copytree(analysis,dest/'validation'/name)
        sources.update([p for p in analysis.rglob('*') if p.is_file()])
        sources.update([reg/f'scored_{name}.json',reg/f'timed_{name}.json',path,
                        root/OLD/f'scored_{name}.json',root/OLD/'pretest_seal.json'])
        latency=read(reg/f'timed_{name}.json')
        check(latency['checkpoint_sha256']==sel['checkpoint_sha256'],'Timing model mismatch')
        model=row_for(root,name,doc['arm'],42,sources)
        base=row_for(root,name,'E0',42,sources)
        model.update(test=s['metrics'],old_test=old['metrics'],origin=s['origin'],old_threshold=old['threshold'],
                     base_validation=base['validation'],base_threshold=base['threshold'],base_budget=base['budget'],
                     errors=report['error_counts'],latency={k:latency[k] for k in ('model_ms','end_to_end_ms')},
                     sizes=sizes,matrix=axis(s['metrics']),examples=report['examples'])
        study['models'][name]=model
        print('Checked',name,model['test']['map50_95'],flush=True)
    return study,sources


def table(folder,name,values):
    with (folder/(name+'.csv')).open('x',encoding='utf-8-sig',newline='') as f:
        data=list(values)
        w=csv.DictWriter(f,fieldnames=list(data[0]))
        w.writeheader()
        w.writerows(data)


def flat(item):
    m=item['validation']
    b=item['budget']
    return dict(model=item['name'],arm=item['arm'],seed=item['seed'],epochs=item['epochs'],
         best_epoch=item['best_epoch'],steps=item['updates'],minutes=item['minutes'],val_threshold=item['threshold'],
         map_train=item['train']['map50_95'],map_val=m['map50_95'],f1_val=m['f1'],
         g1_narrow_tp=m['g1_narrow']['tp'],g1_fp=m['g1_false_alerts'],g2_tp=m['per_class'][CLASSES[1]]['tp'],
         budget_threshold=b['threshold'],budget_narrow_tp=b['g1_narrow']['tp'],budget_narrow_total=b['g1_narrow']['support'],
         budget_g1_tp=b['tp'],budget_g1_fp=b['fp'],budget_fp_per_image=b['fp_per_image'],
         unique_images_mean=item['unique_images'],unique_groups_mean=item['unique_groups'],
         g2_box_visits=item['group_draws'][1],cancelled=item['rejected'],samples=item['samples'],
         g2_cancelled=item['g2_rejected'],g2_images=item['g2_draws'])


def publish(root, dest):
    from .charts import render
    doc=verified(root)
    check(not dest.exists(),'Output exists. Verify the current export or specify a new output version.')
    temp=Path(tempfile.mkdtemp(prefix='v31_build_',dir=dest.parent))
    study,sources=material(root,doc,temp)
    atomic(temp/'study.json',study)
    table(temp,'ablations',(flat(v) for v in study['ablations'].values()))
    table(temp,'seeds',(flat(v) for v in study['paired']))
    table(temp,'detectors',(flat(v) for v in study['models'].values()))
    table(temp,'learning',(dict(model=k,**e) for k,v in study['models'].items() for e in v['history']))
    cols=('map50_95','map50','precision','recall','f1','support','tp','fp','fn')
    table(temp,'metrics',(dict(model=k,split=split,group=g,**{c:base[c] for c in cols})
        for k,v in study['models'].items() for split in ('train','validation','test','base_validation','old_test')
        for g,base in [('all',v[split]),*v[split]['per_class'].items()]))
    table(temp,'timing',(dict(model=k,scope=f,**t) for k,v in study['models'].items() for f,t in v['latency'].items()))
    table(temp,'sizes',(dict(model=k,split='val',group=g,band=b,**x) for k,v in study['models'].items()
                        for g,sizes in v['sizes'].items() for b,x in sizes.items()))
    table(temp,'errors',(dict(model=k,split='val',side=side,kind=kind,count=n) for k,v in study['models'].items()
        for side,kinds in v['errors'].items() for kind,n in kinds.items()))
    render(root,temp,study)
    atomic(temp/'metadata.json',dict(dataset=DATA.name,class_names=list(CLASSES),seed=42,
           default_model=doc['default_model'],arm=doc['arm'],training_version='V3.1',
           runs={n:v['run'] for n,v in doc['models'].items()},sources=hashes(root,sources),
           files=hashes(temp,[p for p in temp.rglob('*') if p.is_file()])))
    temp.rename(dest)
    record(root/REGISTRY/(dest.name+'_export.json'),hashes(root,[dest/'metadata.json']))
    print('Published',dest)


if __name__=='__main__':
    import argparse
    parser=argparse.ArgumentParser()
    parser.add_argument('--output',default='v31')
    args=parser.parse_args()
    root=start()
    check(Path(args.output).name==args.output and args.output.startswith('v31'),'Invalid version')
    publish(root,root/'deliverables'/args.output)
