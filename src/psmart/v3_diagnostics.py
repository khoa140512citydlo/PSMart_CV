"""Supplementary development metrics, error panels and computational cost for sealed V3."""
from tempfile import TemporaryDirectory

from .bootstrap import configure
from .build_public_v0 import read_json, sha256
from .detection_metrics import evaluate
from .v3_protocol import (MODELS, PLAN, NAMES, DEST, cli, checked, create_or_check, file_hashes,
                          registered, verify_seal, verify_files)


def cost(dataset, name, checkpoint):
    import torch
    from torch.utils.flop_counter import FlopCounterMode

    module,_,size,_=cli.MODELS[name]
    backend=cli.import_module("."+module,__package__)
    if name=="ssdlite":
        _,model=backend._load_inference_model(dataset,checkpoint,"cpu",size,class_names=NAMES)
        x=[torch.zeros(3,size,size)]
    else:
        _,_,detector,_=backend._load_detector(dataset,checkpoint,NAMES)
        model=detector.model.float()
        x=torch.zeros(1,3,size,size)
    model.eval()
    n=sum(p.numel() for p in model.parameters())
    with torch.inference_mode(), FlopCounterMode(display=False) as count:
        model(x)
    return dict(parameters=n,flops=int(count.get_total_flops()) or None,
                profile_method=f"torch.utils.flop_counter.FlopCounterMode · CPU FP32 · batch 1 · {size} px · eval, chưa fuse · MAC = 2 FLOPs, chỉ tính toán tử được hỗ trợ")


def diagnostics(root):
    from .v3_analysis import analyze
    dataset=root/DEST
    rows=cli.comparison_rows(dataset,"train")
    val=cli.comparison_rows(dataset,"val")
    for name in MODELS:
        run=registered(root,"main_"+name)
        verify_seal(root,run)
        marker=root/PLAN/("analyzed_"+name+".json")
        if marker.exists():
            verify_files(root,read_json(marker))
            continue
        print("Analyzing",name,flush=True)
        dest=run/name
        selected=read_json(dest/"selection.json")
        checkpoint=run/selected["checkpoint"]
        cutoff=selected["threshold"]
        analysis=dest/"v3_analysis"
        if not analysis.exists():
            with TemporaryDirectory(dir=dest,prefix="analysis_") as t:
                from pathlib import Path
                report=analyze(dataset,val,read_json(dest/"validation_predictions.json"),cutoff,Path(t),class_names=NAMES)
                checked(report["metrics"]==selected["metrics"],"Validation metrics changed")
                (Path(t)/"v3_analysis").rename(analysis)
        verified=read_json(analysis/"analysis.json")
        checked(verified["metrics"]==selected["metrics"] and verified["threshold"]==cutoff,"Inconsistent validation")
        verify_files(analysis,verified["sha256"])
        module,_,size,device=cli.MODELS[name]
        backend=cli.import_module("."+module,__package__)
        predictions=dest/"train_predictions.json"
        if not predictions.exists():
            items=backend.predict(dataset,rows,checkpoint,device=device,image_size=size,class_names=NAMES)
            checked([x["image_id"] for x in items]==[x["image_id"] for x in rows],"Training image mismatch")
            create_or_check(predictions,items)
            cli.release_cuda()
        metrics=evaluate(rows,read_json(predictions),threshold=cutoff,class_names=NAMES)
        profile=cost(dataset,name,checkpoint)
        train=dest/"train_evaluation.json"
        create_or_check(train,dict(metrics=metrics,threshold=cutoff,checkpoint_sha256=sha256(checkpoint),
                                 input_size=size,images=len(rows),augmentation=False,**profile))
        create_or_check(marker,file_hashes(root,[train,predictions,analysis/"analysis.json"]))
        print(name,profile,metrics["map50_95"],flush=True)
