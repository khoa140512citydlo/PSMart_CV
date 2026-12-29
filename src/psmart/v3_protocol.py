"""V3 serial experiment registry. Immutable evidence per phase and resume between models."""
import argparse
import json
import os
from pathlib import Path
from types import SimpleNamespace
from .bootstrap import configure, project_path
from .build_policenta_v3 import VERSION, DEST, NAMES, checked
from .build_public_v0 import read_json, write_json, sha256
from . import run_detector_comparison as cli

MODELS=tuple(cli.MODELS)
PLAN=Path("outputs/experiments/policenta_v3_01")
ORDER=tuple("ABCD")


def rank(m):
    narrow=m["g1_narrow"]["recall"]
    return (m["map50_95"],narrow if narrow is not None else -1,-m["g1_false_alerts"])


def choose_web(metrics_by_model):
    checked(set(metrics_by_model)==set(MODELS),"Expected four detectors")
    return max(MODELS,key=lambda k:rank(metrics_by_model[k]))


def create_or_check(path,doc):
    if path.exists():
        checked(read_json(path)==doc,"Different registry entry "+str(path))
    else:
        with path.open("x",encoding="utf8") as f:
            json.dump(doc,f,ensure_ascii=False,indent=2,allow_nan=False)


def file_hashes(root,paths):
    return {f.relative_to(root).as_posix():sha256(f) for f in paths}


def verify_files(root,records):
    for k,v in records.items():
        checked(sha256(project_path(root,k))==v,"Changed evidence "+k)


def validate_run(root,run,name,plan,purpose,policy,size):
    cfg=read_json(run/"configuration.json")
    sel=read_json(run/"validation_results.json")
    trial=purpose=="trial"
    data=plan["common"]
    expected={**data,"policy":policy,"purpose":purpose,"input_sizes":{name:size},
              "epochs_requested":plan["trial_epochs" if trial else "epochs"],
              "patience":0 if trial else plan["patience"]}
    checked(all(cfg[k]==v for k,v in expected.items()),"Mismatched training configuration")
    checked(list(sel)==[name] and sel[name]==read_json(run/name/"selection.json"),"Mismatched selection")
    s=sel[name]
    trained=s["training"]
    steps=trained.get("optimizer_steps",trained.get("optimizer_updates"))
    checked(steps==trained["epochs_completed"]*data["samples_per_epoch"]//data["batch"],"Skipped optimizer steps")
    checked(not trial or trained["epochs_completed"]==plan["trial_epochs"],"Early stop during controlled trial")
    checked(s["validation_predictions_sha256"]==sha256(run/name/"validation_predictions.json"),"Changed predictions")
    checked(sha256(project_path(run,run/s["checkpoint"]))==s["checkpoint_sha256"],"Changed checkpoint")
    for f,digest in cfg["source_hashes"].items():
        checked(sha256(root/"src/psmart"/(f+".py"))==digest,"Changed training code "+f)
    checked(not cfg["test_used"] and s["validation_images"]==197,"Invalid validation")
    return s


def check_registry(root):
    plan=read_json(root/PLAN/"plan.json")
    verify_files(root,plan["technical_evidence"])
    checked(plan["common"]["lock_sha256"]==sha256(root/DEST/"lock.json"),"Dataset changed")
    return plan

def preregister(root,smoke,pilot):
    path=root/PLAN
    path.mkdir(exist_ok=True,parents=True)
    evidence=[]
    for p,purpose,n in ((smoke,"smoke",12),(pilot,"pilot",197)):
        run=project_path(root,p)
        cfg=read_json(run/"configuration.json")
        checked(cfg["purpose"]==purpose and not cfg["test_used"] and cfg["lock_sha256"]==sha256(root/DEST/"lock.json"),"Invalid pilot")
        results=read_json(run/"validation_results.json")
        evidence.extend([run/"configuration.json",run/"validation_results.json"])
        for name in MODELS:
            sel=results[name]
            t=sel["training"]
            steps=t.get("optimizer_steps",t.get("optimizer_updates"))
            checked(steps==(3 if n==12 else 153) and sel["validation_images"]==n,"Pilot incomplete")
            checked(sha256(run/sel["checkpoint"])==sel["checkpoint_sha256"],"Pilot checkpoint")
            evidence.extend([run/sel["checkpoint"],run/name/"validation_predictions.json",run/name/"orientation.jpg"])
            print(purpose,name,steps,round(t["fit_wall_seconds"],2))
    common={k:cfg[k] for k in ("seed","batch","development_ids","samples_per_epoch","dataset","lock_sha256","manifest_sha256","class_names","ignore_regions_sha256","annotation_scope","precision")}
    checked(common["seed"]==42 and common["batch"]==4 and common["samples_per_epoch"]==612,"Unexpected training budget")
    create_or_check(path/"plan.json",dict(common=common,technical_evidence=file_hashes(root,evidence),
        trial_epochs=5,epochs=30,patience=15,seeds=[42],models=list(MODELS),trial_order=list(ORDER),
        objective="validation mAP50-95, higher narrow G1 recall, fewer G1 false alerts, then declared order",
        threshold="validation micro F1 @ IoU 0.50, highest threshold if tied",
        budget="Pilot 153 updates/epoch. One RTX 4060, serial FP32. Fixed 5-epoch trials, up to 30 epochs per model. One complete seed. Extra 960 diagnostic separate."))


def launch(root,plan,name,policy,trial=False,size=None):
    import contextlib
    from datetime import datetime,timezone
    size=size or cli.MODELS[name][2]
    key="trial_"+policy+"_"+str(size) if trial else "main_"+name
    entry=root/PLAN/(key+".json")
    step="trial" if trial else "train"
    dataset,report=cli.preflight(root,VERSION,(name,))
    if entry.exists():
        saved=read_json(entry)
        verify_files(root,saved["hashes"])
        run=project_path(root,saved["run"])
    else:
        args=SimpleNamespace(step=step,seed=42,batch=4,policy=policy,image_size=size,
                             epochs=plan["trial_epochs" if trial else "epochs"],patience=0 if trial else plan["patience"])
        log=root/PLAN/(key+"_"+datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%S")+".log")
        print("Start",key,log,flush=True)
        with log.open("x",encoding="utf8",buffering=1) as stream,contextlib.redirect_stdout(stream),contextlib.redirect_stderr(stream):
            run=cli.fit(root,dataset,report,args)
    sel=validate_run(root,run,name,plan,step,policy,size)
    files=[run/"configuration.json",run/"validation_results.json",run/name/"selection.json",
           run/name/"validation_predictions.json",run/sel["checkpoint"],*sorted((run/name/"policy").glob("*.json"))]
    create_or_check(entry,dict(run=run.relative_to(root).as_posix(),hashes=file_hashes(root,files)))
    print(key,run.name,rank(sel["metrics"]),flush=True)
    return sel["metrics"]


def registered(root,key):
    rec=read_json(root/PLAN/(key+".json"))
    verify_files(root,rec["hashes"])
    return project_path(root,rec["run"])


def run_trials(root):
    plan=check_registry(root)
    metrics={p:launch(root,plan,"yolo11n",p,True,640) for p in ORDER}
    chosen=max(ORDER,key=lambda p:rank(metrics[p]))
    create_or_check(root/PLAN/"choice.json",dict(policy=chosen,metrics=metrics,reason=plan["objective"]))
    print("Selected",chosen,flush=True)


def run_main(root):
    plan=check_registry(root)
    choice=read_json(root/PLAN/"choice.json")
    for p in ORDER:
        r=registered(root,"trial_"+p+"_640")
        checked(read_json(r/"validation_results.json")["yolo11n"]["metrics"]==choice["metrics"][p],"Trial evidence changed")
    checked(max(ORDER,key=lambda p:rank(choice["metrics"][p]))==choice["policy"],"Trial ranking")
    for name in MODELS:
        launch(root,plan,name,choice["policy"])


def seal(root):
    from .detection_metrics import select_threshold
    plan=check_registry(root)
    choice=read_json(root/PLAN/"choice.json")
    checked(max(ORDER,key=lambda p:rank(choice["metrics"][p]))==choice["policy"],"Policy differs")
    paths=[root/PLAN/"plan.json",root/PLAN/"choice.json",root/DEST/"lock.json",root/DEST/"splits.json",
           root/"src/psmart/v3_protocol.py",root/"src/psmart/detection_metrics.py"]
    models={}
    val=cli.comparison_rows(root/DEST,"val")
    history={}
    for p in ORDER:
        paths.append(root/PLAN/f"trial_{p}_640.json")
        checked(read_json(registered(root,"trial_"+p+"_640")/"validation_results.json")["yolo11n"]["metrics"]==choice["metrics"][p],"Trial mismatch")
    for name in MODELS:
        run=registered(root,"main_"+name)
        dataset,report=cli.preflight(root,VERSION,(name,))
        _,result=cli.trained_models(root,report,run)
        selected=validate_run(root,run,name,plan,"train",choice["policy"],cli.MODELS[name][2])
        threshold,actual=select_threshold(val,read_json(run/name/"validation_predictions.json"),class_names=NAMES)
        checked(threshold==selected["threshold"] and actual==selected["metrics"],"Different threshold or metrics")
        configuration=read_json(run/"configuration.json")
        checked(report["pretrained"]==configuration["pretrained"],"Unexpected weights")
        paths.extend(root/"src/psmart"/(key+".py") for key in configuration["source_hashes"])
        for h in selected["training"]["policy_history"]:
            checked(history.setdefault(h["epoch"],h)==h,"Inconsistent sampling/augmentation")
        models[name]=dict(run=run.relative_to(root).as_posix(),threshold=threshold,
                          checkpoint_sha256=selected["checkpoint_sha256"],metrics=actual)
        paths.append(root/PLAN/("main_"+name+".json"))
    default=choose_web({k:v["metrics"] for k,v in models.items()})
    target=root/PLAN/"pretest_seal.json"
    if not target.exists():
        for r in models.values():
            checked(not list((root/r["run"]).glob("test*")),"Attempted test before sealing")
    create_or_check(target,dict(dataset=VERSION,seeds=[42],models=models,default_model=default,
        policy=choice["policy"],hashes=file_hashes(root,paths),lock_sha256=plan["common"]["lock_sha256"],
        test_ids=read_json(root/DEST/"splits.json")["test"]))
    print("Sealed",sha256(target),default,flush=True)


def verify_seal(root,run):
    """Read-only verification for analysis, publication and recovery of completed runs."""
    path=root/PLAN/"pretest_seal.json"
    doc=read_json(path)
    verify_files(root,doc["hashes"])
    checked(set(doc["models"])==set(MODELS) and doc["dataset"]==VERSION and doc["seeds"]==[42]
            and doc["lock_sha256"]==sha256(root/DEST/"lock.json") and len(doc["test_ids"])==112
            and doc["test_ids"]==read_json(root/DEST/"splits.json")["test"],"Incomplete pretest lock")
    checked(doc["default_model"]==choose_web({k:v["metrics"] for k,v in doc["models"].items()}),"Wrong demo model")
    runs=[]
    for name in MODELS:
        r=registered(root,"main_"+name)
        item=doc["models"][name]
        selected=read_json(r/name/"selection.json")
        checked(item["run"]==r.relative_to(root).as_posix() and all(item[k]==selected[k] for k in
                    ("threshold","checkpoint_sha256","metrics")),"Undeclared model or selection")
        runs.append(r)
    checked(run in runs,"Unregistered run")
    return doc


def reserve_test(root,run,name,seal_sha256):
    """Allow a single attempt, even across simultaneous CLI invocations."""
    marker=root/PLAN/("scored_"+name+".json")
    checked(not marker.exists() and not (run/"test").exists() and not list(run.glob("test_attempt_*")),
            "Existing or interrupted test. Preserve and inspect first.")
    with (root/PLAN/("attempt_"+name+".json")).open("x",encoding="utf8") as f:
        json.dump(dict(run=run.relative_to(root).as_posix(),pretest_sha256=seal_sha256),f)


def require_seal(root,run):
    """Called from score_test immediately before opening the holdout, including direct CLI."""
    doc=verify_seal(root,run)
    name=next(k for k,v in doc["models"].items() if root/v["run"]==run)
    reserve_test(root,run,name,sha256(root/PLAN/"pretest_seal.json"))
    return doc


def test_once(root):
    for name in MODELS:
        run=registered(root,"main_"+name)
        doc=verify_seal(root,run)
        out=run/"test/results.json"
        marker=root/PLAN/("scored_"+name+".json")
        if not out.exists():
            checked(not marker.exists() and not list(run.glob("test_attempt_*")),"Interrupted attempt. Preserve and inspect first.")
            dataset,report=cli.preflight(root,VERSION,(name,))
            cli.score_test(root,dataset,report,run,dataset.name)
        attempt=read_json(root/PLAN/("attempt_"+name+".json"))
        checked(attempt==dict(run=run.relative_to(root).as_posix(),pretest_sha256=sha256(root/PLAN/"pretest_seal.json")),
                "Different attempt or pretest seal")
        result=read_json(out)
        predictions=out.parent/(name+"_predictions.json")
        checked([row["image_id"] for row in read_json(predictions)]==doc["test_ids"],"Wrong test image order")
        checked(result["image_ids"]==doc["test_ids"] and result["lock_sha256"]==doc["lock_sha256"] and
                all(result["models"][name][k]==doc["models"][name][k] for k in ("threshold","checkpoint_sha256")),
                "Incompatible test evidence")
        create_or_check(marker,file_hashes(root,[out,out.parent/(name+"_predictions.json")]))


def verify_timings(name,folder,doc,expected_ids):
    import math
    import statistics

    report=read_json(folder/"results.json")
    required=dict(dataset="data/processed/"+VERSION,lock_sha256=doc["lock_sha256"],
                  image_ids=expected_ids,split="val",batch=1,precision="fp32",sampling_seed=42,
                  class_names=list(NAMES),warmup="First five images repeated twice per model")
    checked(all(report.get(k)==v for k,v in required.items()) and list(report["models"])==[name],
            "Latency protocol mismatch")
    item=report["models"][name]
    checked(all(item[k]==doc["models"][name][k] for k in ("threshold","checkpoint_sha256")),
            "Latency checkpoint or threshold mismatch")
    times=read_json(folder/(name+".json"))
    checked([r["image_id"] for r in times]==expected_ids,"Latency order changed")
    for k in ("model_ms","end_to_end_ms"):
        values=[r[k] for r in times]
        checked(all(math.isfinite(v) and v>0 for v in values) and
                item[k]==dict(median=statistics.median(values),
                              p90=statistics.quantiles(values,n=10,method="inclusive")[8]),
                "Latency statistics mismatch")


def timing(root):
    import random

    val_ids=read_json(root/DEST/"splits.json")["val"]
    expected_ids=random.Random(42).sample(val_ids,40)
    for name in MODELS:
        run=registered(root,"main_"+name)
        doc=verify_seal(root,run)
        verify_files(root,read_json(root/PLAN/("scored_"+name+".json")))
        if not list(run.glob("latency_*/results.json")):
            dataset,report=cli.preflight(root,VERSION,(name,))
            cli.measure_latency(root,dataset,report,run)
        reports=list(run.glob("latency_*/results.json"))
        checked(len(reports)==1,"Ambiguous latency report")
        verify_timings(name,reports[0].parent,doc,expected_ids)
        create_or_check(root/PLAN/("timed_"+name+".json"),file_hashes(root,[reports[0],reports[0].parent/(name+".json")]))


def publish(root):
    from .plot_v3 import publish as write_plots
    runs={name:registered(root,"main_"+name) for name in MODELS}
    trials={p:registered(root,"trial_"+p+"_640") for p in ORDER}
    doc=verify_seal(root,runs["ssdlite"])
    for name in runs:
        for phase in ("scored","timed","analyzed"):
            verify_files(root,read_json(root/PLAN/(phase+"_"+name+".json")))
    write_plots(root,runs,doc["default_model"],trials,root/"deliverables/v3")

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--dataset",required=True,choices=(VERSION,))
    p.add_argument("stage",choices=("budget","trials","train","resolution","seal","test","timing","analyze","publish"))
    p.add_argument("--smoke")
    p.add_argument("--pilot")
    args=p.parse_args()
    root=configure()
    os.environ.update(CUBLAS_WORKSPACE_CONFIG=":4096:8",YOLO_OFFLINE="true",YOLO_AUTOINSTALL="false")
    if args.stage=="budget":
        preregister(root,args.smoke,args.pilot)
    elif args.stage=="trials":
        run_trials(root)
    elif args.stage=="resolution":
        launch(root,check_registry(root),"yolo11n",read_json(root/PLAN/"choice.json")["policy"],True,960)
    elif args.stage=="train":
        run_main(root)
    elif args.stage=="analyze":
        from .v3_diagnostics import diagnostics
        diagnostics(root)
    else:
        {"seal":seal, "test":test_once, "timing":timing, "publish":publish}[args.stage](root)


if __name__=="__main__":
    main()
