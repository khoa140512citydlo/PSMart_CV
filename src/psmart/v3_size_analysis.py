"""Measure recall by short edge on original validation images before opening final test."""
from .bootstrap import configure
from .build_public_v0 import read_json
from .detection_metrics import _multiclass_truth, _predictions_by_image, _match_multiclass_image
from .policenta_detector_data import comparison_rows
from .v3_protocol import DEST, NAMES, ORDER, MODELS, PLAN, checked, registered, create_or_check


def breakdown(rows, predictions, threshold, metrics):
    by_image = _predictions_by_image(predictions, class_count=3)
    truth = _multiclass_truth(rows, 3)
    checked(by_image.keys()==truth.keys(), "Expected same validation images")
    bins = ["<16", "16–<32", "32–<64", "≥64"]
    counts = {name: {key: dict(support=0, localized=0, classified=0, tp=0, low_score=0) for key in bins} for name in NAMES}
    for image_id, (targets, labels, ignored, gain, full) in truth.items():
        if full:
            continue
        boxes, scores, classes = by_image[image_id]
        _, matched, located, _, omitted = _match_multiclass_image(boxes,classes,targets,labels,ignored,(0.5,))
        active = (scores >= threshold) & ~omitted
        for i, (box,cid) in enumerate(zip(targets,labels,strict=True)):
            short = min(box[2]-box[0],box[3]-box[1])*gain
            key = bins[sum(short >= size-1e-10 for size in (16,32,64))]
            r = counts[NAMES[cid]][key]
            r["support"] += 1
            r["localized"] += int(((located==i)&active).any())
            r["classified"] += int(((located==i)&active&(classes==cid)).any())
            r["tp"] += int(((matched[0]==i)&active).any())
            r["low_score"] += int(((matched[0]==i)&(scores<threshold)).any())
    for name, buckets in counts.items():
        for k in ("tp","support"):
            checked(sum(r[k] for r in buckets.values())==metrics["per_class"][name][k],"Unexpected class totals")
            if name==NAMES[0]:
                checked(sum(buckets[key][k] for key in bins[:2])==metrics["g1_narrow"][k],"Narrow G1 totals")
        for group in buckets.values():
            group["recall"] = group["tp"]/group["support"] if group["support"] else None
    checked(sum(r["localized"] for a in counts.values() for r in a.values())==metrics["localization"]["tp"],"Localization")
    return counts


def main():
    root=configure()
    rows=comparison_rows(root/DEST,"val")
    policy=read_json(root/PLAN/"choice.json")["policy"]
    for key in [*("trial_"+p+"_640" for p in ORDER),"trial_"+policy+"_960",*("main_"+n for n in MODELS)]:
        if not (root/PLAN/(key+".json")).is_file():
            continue
        run=registered(root,key)
        name,sel=next(iter(read_json(run/"validation_results.json").items()))
        predictions=read_json(run/name/"validation_predictions.json")
        bins=breakdown(rows,predictions,sel["threshold"],sel["metrics"])
        create_or_check(run/name/"sizes_validation.json",dict(split="val",class_names=list(NAMES),
            short_edge_reference=640,checkpoint_sha256=sel["checkpoint_sha256"],threshold=sel["threshold"],bins=bins))
        print(key, "G2", [sum(v[k] for v in bins[NAMES[1]].values()) for k in ("support","localized","classified","tp","low_score")])


if __name__=="__main__":
    main()
