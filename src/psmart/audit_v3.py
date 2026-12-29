"""Audit V3 inputs, generate blind replicated sample, and validate visual batches."""
from collections import Counter, defaultdict
import argparse
from datetime import datetime, timezone
import json
import random

from .bootstrap import configure, project_path
from .void_v3_sheets import V2, WORK, contact
from .build_public_v0 import read_csv, read_json, write_json, sha256
from .recheck_policenta import audit_source, protected_test_ids

RULE = "00b7faca6e5a2fc888118ecc7f84144d8881b326ba9cf898df56005c3f3698bc"
TAGS = {"1":"G1","a":"G1","2":"G2","3":"G3","d":"ignore","l":"ignore","u":"ignore","x":"excluded_wrong"}


def read_batches(folder, pattern, counts, partial=False):
    result={}
    for f in sorted(folder.glob(pattern)):
        stamp=datetime.fromtimestamp(f.stat().st_mtime, timezone.utc).isoformat()
        for k,v in read_json(f).items():
            if k in result or k not in counts or not isinstance(v,str) or not v:
                raise ValueError((k,v,f))
            seq="" if v=="-" else v
            if len(seq)!=counts[k] or set(seq)-TAGS.keys():
                raise ValueError((k,seq,counts[k],f))
            result[k]=(seq,f.parent.name,stamp,f.relative_to(folder).as_posix())
    if not partial and counts.keys()!=result.keys():
        raise ValueError(sorted(counts.keys()-result.keys()))
    return result


def catalog(root):
    work=root/WORK
    if sha256(work/"rules.md")!=RULE:
        raise ValueError("Review protocol has changed")
    m={r["code"]:r for r in read_csv(root/V2/"manifest.csv")}
    g={k:[] for k in m}
    for r in read_csv(root/V2/"nhan_theo_void.csv"):
        g[r["code"]].append(r)
    for k,v in g.items():
        v.sort(key=lambda r:int(r["source_line"]))
        if len(v)!=int(m[k]["source_voids"]) or len(set(r["source_line"] for r in v))!=len(v):
            raise ValueError(k)
    return work,m,g


def phash(im):
    import numpy as np
    gray=np.asarray(im.convert("L").resize((32,32)),dtype=float)
    basis=np.cos((np.arange(32)+.5)*np.arange(8)[:,None]*np.pi/32)
    a=(basis @ gray @ basis.T).ravel()[1:]
    return int.from_bytes(np.packbits(a>np.median(a)).tobytes(),"big")


def pairs(root,work,m,g):
    from PIL import Image,ImageDraw
    raw,summary=audit_source(root)
    protected=set(protected_test_ids(root,raw))
    ids={r["image_id"]:k for k,r in m.items()}
    if len(m)!=len(ids) or ids.keys()!=raw.keys():
        raise ValueError("Raw ID inventory mismatch")
    groups=defaultdict(set)
    lookup={}
    old_test=set()
    for source in sorted((root/"data/processed").glob("*/manifest.csv"))+[root/"data/processed/public_test/v001/manifest.csv"]:
        for r in read_csv(source):
            if r["split"]=="test" and r["image_id"] in ids:
                old_test.add(r["image_id"])
    failures=[]
    for k,r in m.items():
        if r["split"]!="test_related":
            groups[r["group_id"]].add(r["split"])
        if r["image_id"] in protected|old_test and r["split"] in ("train","val"):
            failures.append(k)
        with Image.open(root/V2/r["image_path"]) as im:
            if im.size!=(416,416) or im.getexif().get(274,1)!=1 or sha256(root/V2/r["image_path"])!=r["sha256"]:
                raise ValueError(k)
            lookup[k]=(phash(im),phash(im.crop((42,42,374,374))))
    suspects={}
    for i,(k,(h,c)) in enumerate(lookup.items()):
        for j,(b,d) in list(lookup.items())[:i]:
            p,q=(h^b).bit_count(),(c^d).bit_count()
            if min(p,q)<=10 or (p<=17 and q<=14):
                suspects[tuple(sorted((k,j)))]=[p,q]
    for pair in read_json(root/"outputs/audits/policenta_reviewed_v1_scenes/phash_review.json"):
        if pair["a"] in ids and pair["b"] in ids:
            suspects.setdefault(tuple(sorted([ids[pair["a"]],ids[pair["b"]]])),[pair["full_distance"],pair["crop_distance"]])
    bad_groups={k:sorted(v) for k,v in groups.items() if len(v)>1 or not k}
    summary.update(protected=len(protected),old_test=len(old_test),protected_in_dev=failures,group_leaks=bad_groups,
                   duplicate_boxes={k:len(v)-len(set(r["bounds_xyxy"] for r in v)) for k,v in g.items()
                                    if len(v)!=len(set(r["bounds_xyxy"] for r in v))},
                   candidates=[dict(a=a,b=b,splits=[m[a]["split"],m[b]["split"]],distances=dist) for (a,b),dist in sorted(suspects.items())])
    print(json.dumps({**summary,"candidates":len(suspects)}))
    target=work/"pairs"
    target.mkdir(exist_ok=False)
    write_json(target/"inventory.json",summary)
    for start in range(0,len(suspects),24):
        out=Image.new("RGB",(6*185,8*204),"#11202b")
        draw=ImageDraw.Draw(out)
        for i,(a,b) in enumerate(sorted(suspects)[start:start+24]):
            for j,k in enumerate((a,b)):
                x=(2*(i%3)+j)*185
                y=i//3*204
                with Image.open(root/V2/m[k]["image_path"]) as im:
                    out.paste(im.resize((182,182)),(x,y))
                draw.text((x+2,y+182),f'{i+start+1}  {k} {m[k]["split"]}',fill="white" if i%2 else "yellow")
        out.save(target/f"pairs{start:03}.jpg",quality=92)


def select(work,m,g,first):
    rng=random.Random(42)
    sample={}
    for split in ("train","val"):
        pool=defaultdict(list)
        for k,(seq,*_) in sorted(first.items()):
            if m[k]["split"]!=split:
                continue
            for symbol,r in zip(seq,g[k],strict=True):
                tag=TAGS[symbol]
                a,b,c,d=json.loads(r["bounds_xyxy"])
                strata=[tag]
                if tag=="G1" and min(c-a,d-b)*640<32:
                    strata.append("narrow")
                if r["group"] in ("G4","G5"):
                    strata.append("old_"+r["group"])
                if r["previous_group"]=="G6":
                    strata.append("old_G6")
                if r["group"] in ("G1","G2","G3") and tag!=r["group"]:
                    strata.append("changed")
                for s in strata:
                    if k not in pool[s]:
                        pool[s].append(k)
        for tag,keys in sorted(pool.items()):
            for k in rng.sample(keys,min(len(keys),6 if tag in ("G2","changed") else 3)):
                sample.setdefault(k,[]).append(tag)
    for k in ("P020","P254","P203","P251","P742","P209"):
        sample.setdefault(k,[]).append("calibration")
    return sample


def main():
    root=configure()
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action",choices=("pairs","progress","sample","disagree"))
    args=parser.parse_args()
    work,m,g=catalog(root)
    if args.action=="pairs":
        pairs(root,work,m,g)
        return
    counts={k:len(v) for k,v in g.items()}
    first=read_batches(work,"blind_*/*.json",counts,args.action=="progress")
    print(len(first),sum(counts[k] for k in first),dict(Counter(t[1] for t in first.values())))
    if args.action=="progress":
        return
    sample=select(work,m,g,first)
    path=work/"sample"
    if args.action=="sample":
        path.mkdir(exist_ok=False)
        write_json(path/"sample.json",sample)
        print(len(sample),sum(counts[k] for k in sample))
        for i in range(0,len(sample),10):
            contact(root/V2,m,g,sorted(sample)[i:i+10],128).save(path/f"b{i:02}.jpg",quality=94)
        return
    second=read_batches(work,"repeat/*.json",{k:counts[k] for k in sample})
    for k in sorted(sample):
        disagree=[r["source_line"] for a,b,r in zip(first[k][0],second[k][0],g[k],strict=True) if TAGS[a]!=TAGS[b]]
        if disagree:
            print(k,first[k][0],second[k][0],",".join(disagree))


if __name__=="__main__":
    main()
