"""Build or verify the immutable three-class Policenta v15 comparison package."""
import argparse
from collections import Counter,defaultdict
import json
from pathlib import Path
import shutil
from statistics import median
from tempfile import TemporaryDirectory

from .audit_v3 import RULE, TAGS, V2, catalog, read_batches, select
from .audit_policenta_void import source_regions
from .bootstrap import configure, project_path
from .build_policenta_void_g1_g5 import FULL, PARTS, verify as verify_v2
from .build_public_v0 import read_csv, read_json, sha256, write_json
from .freeze_policenta_void import yolo_row
from .gap_review import write_csv

VERSION="policenta_void_3class_v3"
DEST=Path("data/processed")/VERSION
NAMES=("G1 Trống thật","G2 Hở giữa","G3 Hở trên")
EXPECTED={"train":(682,4637),"val":(197,1294),"test":(112,754),"test_related":(54,372)}
LINKS={"P772":"P762","P799":"P588"}
SCOPE="original_source_void_only"


def checked(condition, message):
    if not condition:
        raise ValueError(message)


def audit_material(work,m,g):
    sheets=read_json(work/"sheets.json")
    counts={k:len(v) for k,v in g.items()}
    checked({k:v for s in sheets.values() for k,v in s["codes"].items()}==counts,"Review inventory")
    for k,s in sheets.items():
        checked(sha256(work/"blind"/(k+".jpg"))==s["sha256"],"Changed contact "+k)
    inventory=read_json(work/"pairs/inventory.json")
    checked(not any(inventory[k] for k in ("duplicate_boxes","protected_in_dev","group_leaks","exact_duplicate_groups")),"Unresolved data issues")
    review=read_json(work/"pairs/review.json")["review"]
    for i,(p,d) in enumerate(zip(inventory["candidates"],review,strict=True),1):
        checked(d["id"]==i and (not d["same_scene"] or m[p["a"]]["split"]==m[p["b"]]["split"]),"Unresolved scene pair")
    first=read_batches(work,"blind_*/*.json",counts)
    sample=select(work,m,g,first)
    checked(sample==read_json(work/"sample/sample.json"),"Changed repeat sample")
    repeat=read_batches(work,"repeat/*.json",{k:counts[k] for k in sample})
    adj=read_json(work/"adjudication.json")
    conflicts=[(k,i) for k in sorted(sample) for i,(a,b) in enumerate(zip(first[k][0],repeat[k][0],strict=True)) if TAGS[a]!=TAGS[b]]
    settled=dict(zip(conflicts,adj["sequence"],strict=True))
    return first,repeat,settled,adj


def viewer(stage,manifest,ledger):
    items={r["code"]:dict(image=r["image_path"],split=r["split"],regions=[]) for r in manifest}
    for r in ledger:
        coords=list(map(float,r["source_void_row"].split()[1:]))
        poly=list(zip(coords[::2],coords[1::2])) if r["source_shape"]=="polygon" else []
        items[r["code"]]["regions"].append([r["source_line"],r["group"] or r["status"],json.loads(r["bounds_xyxy"]),r["reason"],poly])
    page="""<!doctype html><html lang=vi><meta charset=utf-8><meta name=viewport content="width=device-width,initial-scale=1">
<title>Tra cứu Void · Policenta V3</title><style>body{background:#0d2230;color:white;font:16px system-ui;margin:auto;max-width:1150px;padding:1em}
main{display:grid;grid-template-columns:60% 1fr;gap:1em}button,select{font:inherit;padding:.5em}canvas{width:100%}li{padding:.4em}li:hover{background:#253e50}@media(max-width:700px){main{display:block}}</style>
<h1>Policenta V3 · Void gốc</h1><button id=prev>Trước</button> <select aria-label="Ảnh" id=sel></select> <button id=next>Sau</button>
<p>G1 Trống thật · G2 Hở giữa · G3 Hở trên · Di chuột lên từng dòng để xem riêng.</p>
<main><canvas width=1000 height=1000 id=photo></canvas><section><b id=detail></b><ol id=rows></ol></section></main>
<script>const db=DATA, codes=Object.keys(db).sort().reverse().sort((a,b)=>a[0]===b[0]?a.localeCompare(b):b.localeCompare(a)),ctx=photo.getContext('2d');
for(let c of codes)sel.add(new Option(c+' · '+db[c].split,c));
function show(){const item=db[sel.value],img=new Image(); rows.replaceChildren();
detail.textContent=item.regions.some(r=>r[1].startsWith('G'))?item.regions.length+' Void nguồn':'Bỏ qua toàn ảnh';
function paint(one){if(!img.complete || db[sel.value]!==item)return;ctx.drawImage(img,0,0,1000,1000);
for(let [n,t,b,r,p] of item.regions){if(one&&one!==n)continue;let [x,y,X,Y]=b.map(x=>1000*x);
ctx.strokeStyle=ctx.fillStyle=({G1:'#ff6548',G2:'#5bf1ed',G3:'#fce476',ignore:'#d7e0e8',excluded_wrong:'#c1a8ff'})[t];
ctx.lineWidth=3;ctx.strokeRect(x,y,X-x,Y-y);if(p.length){ctx.beginPath();p.forEach(([u,v])=>ctx.lineTo(1000*u,1000*v));ctx.closePath();ctx.stroke()}
ctx.font='bold 20px sans-serif';let s=n+' '+t,w=ctx.measureText(s).width+8;x=Math.min(x,1000-w);y=Math.max(24,y);ctx.fillRect(x,y-24,w,24);ctx.fillStyle='#041315';ctx.fillText(s,x+4,y-4)}}
img.onload=()=>paint();img.src=item.image;for(let [n,t,b,r] of item.regions){let li=document.createElement('li');li.value=+n;li.textContent=t+' · '+r;li.onmouseenter=()=>paint(n);li.onmouseleave=()=>paint();rows.append(li)}}
sel.onchange=show;prev.onclick=()=>{sel.selectedIndex=(sel.selectedIndex+codes.length-1)%codes.length;show()};next.onclick=()=>{sel.selectedIndex=(sel.selectedIndex+1)%codes.length;show()};if(db[location.hash.slice(1)])sel.value=location.hash.slice(1);show()</script></html>"""
    (stage/"tra_cuu.html").write_text(page.replace("DATA",json.dumps(items,ensure_ascii=False).replace("<","\\u003c")),encoding="utf-8")


def contents(root,stage):
    import yaml
    work,m,g=catalog(root)
    first,repeat,settled,adj=audit_material(work,m,g)
    rules=(work/"rules.md").read_text(encoding="utf-8")
    reason={line.split("|")[1].strip():line.split("|")[3].strip() for line in rules.splitlines() if line.startswith("| ")}
    manifest,ledger,decisions=[],[],[]
    ignored,stats,transitions,rechecks={},{},{},{}
    for split in PARTS:
        (stage/"labels"/split).mkdir(parents=True)
        (stage/"images"/split).mkdir(parents=True)
        s=Counter(images=0,source_voids=0,fully_ignored=0,confirmed_negative=0,eligible=0,excluded_wrong=0,ignore=0,G1=0,G2=0,G3=0,narrow_g1=0)
        oldnew,cross,causes=Counter(),Counter(),Counter()
        groups,sampling=set(),set()
        sizes=defaultdict(list)
        for k,r in m.items():
            if r["split"]!=split:
                continue
            rid=r["image_id"]
            anchor=m[LINKS.get(k,k)]
            checked(anchor["split"]==split,"Sampling group leakage")
            if r["group_id"]:
                groups.add(r["group_id"])
                sampling.add(anchor["group_id"])
            regions=g[k]
            raw=source_regions(project_path(root,regions[0]["source_label_path"])) if regions else []
            targets,mask=[],[]
            for i,(v,orig,symbol) in enumerate(zip(regions,raw,first[k][0],strict=True)):
                checked(orig["raw_row"]==v["source_void_row"] and orig["line"]==int(v["source_line"]) and
                        tuple(json.loads(v["bounds_xyxy"]))==orig["bounds"] and v["image_id"]==rid,"Changed source "+k)
                decision={"code":k,"image_id":rid,"source_line":v["source_line"],"rule":"V3.1","blind":symbol,
                          "batch":first[k][3],"first_at":first[k][2],"repeat":"","repeat_at":"","adjudicated":""}
                chosen=symbol
                reviewer="AI "+first[k][1]
                when=first[k][2]
                if k in repeat:
                    b=repeat[k][0][i]
                    decision.update(repeat=b,repeat_at=repeat[k][2])
                    cross[TAGS[symbol]+">"+TAGS[b]]+=1
                    if (k,i) in settled:
                        chosen=settled[k,i]
                        decision["adjudicated"]=chosen
                        reviewer,when=adj["reviewer"],adj["reviewed_at"]
                tag=TAGS[chosen]
                decision.update(final=chosen,reviewer=reviewer,reviewed_at=when,reason=reason[chosen])
                decisions.append(decision)
                oldnew[(v["group"] or v["status"])+">"+tag]+=1
                s[tag]+=1
                encoded=""
                if tag[0]=="G":
                    encoded=str(int(tag[1])-1)+" "+yolo_row(orig).split(maxsplit=1)[1]
                    targets.append(encoded)
                    l,t,h,b=orig["bounds"]
                    short=min(h-l,b-t)*640
                    sizes[tag].append(short)
                    s["narrow_g1"]+=int(tag=="G1" and short<32)
                elif tag=="ignore":
                    causes[chosen]+=1
                    mask.append(dict(source_line=orig["line"],status=tag,bounds_xyxy=orig["bounds"]))
                ledger.append({**v,**decision,"v2_group":v["group"],"v2_status":v["status"],"v2_reason":v["reason"],
                               "group":tag if encoded else "","status":"classified" if encoded else tag,"yolo_row":encoded})
            if mask:
                ignored[rid]=mask
            checked(len(targets)==len(set(targets)),"Repeated detector target")
            label=f"labels/{split}/{rid}.txt"
            (stage/label).write_bytes("".join(line+"\n" for line in targets).encode("ascii"))
            shutil.copyfile(root/V2/r["image_path"],stage/r["image_path"])
            manifest.append({**r,"sampling_group":anchor["group_id"],"label_path":label,"label_sha256":sha256(stage/label),
                             "classified_voids":len(targets),"ignored_voids":len(mask),"excluded_wrong":len(regions)-len(targets)-len(mask),
                             "confirmed_negative":0,"ignore_full_image":int(not targets),"width":416,"height":416})
            s.update(images=1,source_voids=len(regions),fully_ignored=int(not targets),eligible=int(bool(targets) and split!="test_related"))
        checked((s["images"],s["source_voids"])==EXPECTED[split] and sum(s[t] for t in set(TAGS.values()))==s["source_voids"],split)
        checked(split not in ("train","val") or min(s[t] for t in ("G1","G2","G3"))>0,"Development class absent")
        stats[split]={**s,"groups":len(groups) or None,"sampling_groups":len(sampling) or None,"ignore_reasons":dict(causes),
                      "narrow_g1_ratio":s["narrow_g1"]/s["G1"] if s["G1"] else None,
                      "short_edge_at_640":{t:dict(min=min(a),median=median(a),max=max(a),under32=sum(x<32 for x in a)) for t,a in sizes.items()}}
        transitions[split]=oldnew
        if cross:
            rechecks[split]=cross
    order={k:i for i,k in enumerate(m)}
    for table in (manifest,ledger,decisions):
        table.sort(key=lambda r:order[r["code"]])
    write_csv(stage/"manifest.csv",manifest)
    write_csv(stage/"nhan_theo_void.csv",ledger)
    write_csv(stage/"decisions.csv",decisions)
    write_json(stage/"ignore_regions.json",ignored)
    write_json(stage/"confirmed_negatives.json",[])
    write_json(stage/"ignore_full_image.json",[r["code"] for r in manifest if r["ignore_full_image"]])
    write_json(stage/"splits.json",{s:[r["image_id"] for r in manifest if r["split"]==s] for s in PARTS})
    spec={"path":(root/DEST).as_posix(),**{s:"images/"+s for s in PARTS[:-1]},"nc":3,"names":dict(enumerate(NAMES)),
          "annotation_scope":SCOPE,"ignore_regions":"ignore_regions.json"}
    (stage/"data_spec.yaml").write_text(yaml.safe_dump(spec,sort_keys=False,allow_unicode=True),encoding="utf-8")
    double=[d for d in decisions if d["repeat"]]
    reviewed=len(double)
    agree=reviewed-len(settled)
    corrected=sum(TAGS[d["final"]]!=TAGS[d["blind"]] for d in double)
    write_json(stage/"audit.json",dict(splits=stats,v2_to_v3=transitions,repeat_matrix=rechecks,agreement=agree/reviewed,
                                     repeat_voids=reviewed,conflicts=len(settled),changed=corrected))
    for p in ("rules.md","examples.jpg","adjudication.json","sample/sample.json","pairs/inventory.json","pairs/review.json","pairs/pairs000.jpg"):
        shutil.copyfile(work/p,stage/Path(p).name)
    viewer(stage,manifest,ledger)
    lines=["# Policenta v15 · V3", "", "Bản chia tùy chỉnh · 1.045 ảnh 416 × 416 · 7.057 dòng Void gốc · 5 đa giác xuất khung bao.",
           "[Tra ảnh](tra_cuu.html) · [Quy tắc](rules.md) · [Ví dụ](examples.jpg) · [Sổ từng dòng](nhan_theo_void.csv) · [Khóa](lock.json)", "",
           "| Tập | Ảnh | Thực dùng | Nhóm V2 | Void | G1 | G2 | G3 | G1 hẹp | Bỏ qua vùng | Sai đối tượng | Bỏ qua ảnh |",
           "|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|"]
    for sp,r in stats.items():
        lines.append("| "+sp+" | "+" | ".join(str(r[x] if r[x]!=None else "chưa gán") for x in
            "images eligible groups source_voids G1 G2 G3 narrow_g1 ignore excluded_wrong fully_ignored".split())+" |")
    lines+=["",f"Kiểm tra lặp bởi tác nhân AI trên {len(repeat)} ảnh phân tầng. Đồng ý {agree}/{reviewed} ({agree/reviewed:.1%}) theo lớp hoặc trạng thái. "
            f"Đã phân xử {len(settled)} bất đồng và đổi {corrected} kết luận so với lượt đầu. Mẫu ưu tiên ca khó, chưa có xác nhận người thật.",
            "Không có ảnh âm đã xác nhận cả ba lớp. Bỏ qua toàn ảnh khi chưa có đối tượng đủ căn cứ. Ngoài Void không bảo đảm gắn nhãn hết. "
            "Test đã từng chấm trong V2. 54 ảnh liên quan test chỉ tra cứu. Không dùng kết quả để suy ra mức tồn kho.",
            "Giữ mã nhóm V2. Khi lấy mẫu, P762/P772 và P588/P799 tính chung theo từng cặp. P491 dòng 3–4 chồng lấn, giữ cả hai ở vùng bỏ qua.",
            "[Kích thước, lý do, chuyển lớp và rà lặp](audit.json) · [Kiểm kê](inventory.json) · [Cặp gần trùng](review.json) · [Ca phân xử](adjudication.json).",
            "Cạnh ngắn dưới 32 px sau khi quy cạnh dài về 640 là hẹp. Đọc mã lý do trong rules.md.",
            "[Policenta v15](https://universe.roboflow.com/policenta/empty-shelf-detection/dataset/15) · CC BY 4.0 theo bản xuất. Đã phân nhóm Void và xử lý nhãn một phần."]
    (stage/"dataset_card.md").write_text("\n".join(lines),encoding="utf-8")
    inputs=[root/V2/"lock.json",root/V2/"manifest.csv",root/V2/"nhan_theo_void.csv",work/"sheets.json",work/"rules.md",work/"adjudication.json",
            *sorted(work.glob("blind_*/*.json")),*sorted((work/"repeat").glob("*.json"))]
    return {"dataset_version":VERSION,"source":"policenta_v15","source_voids":len(ledger),"status":"locked_partial_labels",
            "class_names":NAMES,"splits":stats,"input_sha256":{f.relative_to(root).as_posix():sha256(f) for f in inputs},
            "metadata_sha256":{f.name:sha256(f) for f in stage.iterdir() if f.is_file()}}


def verify(root,dataset):
    lock=read_json(dataset/"lock.json")
    checked(dataset.name==VERSION and lock["dataset_version"]==VERSION and lock["source_voids"]==7057 and
            lock["source"]=="policenta_v15" and lock["status"]=="locked_partial_labels" and tuple(lock["class_names"])==NAMES,"Wrong lock")
    for key,base in (("input_sha256",root),("metadata_sha256",dataset)):
        for path,digest in lock[key].items():
            checked(sha256(project_path(base,path))==digest,"Changed "+path)
    checked(sha256(dataset/"rules.md")==RULE,"Wrong protocol")
    old=read_csv(root/V2/"manifest.csv")
    rows=read_csv(dataset/"manifest.csv")
    checked(len(old)==len(rows)==1045,"Wrong manifest length")
    for r,prior in zip(rows,old,strict=True):
        checked(all(r[k]==prior[k] for k in ("code","image_id","sha256","split","source_split","source_voids","group_id","image_path")),"Split or image changed")
        for path,digest in (("image_path","sha256"),("label_path","label_sha256")):
            checked(sha256(project_path(dataset,r[path]))==r[digest],"Changed "+r[path])
    for folder,key in (("images","image_path"),("labels","label_path")):
        checked({p.relative_to(dataset).as_posix() for p in (dataset/folder).glob("*/*")}=={r[key] for r in rows},"Unexpected files")
    for part,expected in EXPECTED.items():
        s=lock["splits"][part]
        checked((s["images"],s["source_voids"])==expected and s["images"]==sum(r["split"]==part for r in rows),"Split statistics")
    return lock


def main():
    root=configure()
    parser=argparse.ArgumentParser(description=__doc__)
    action=parser.add_mutually_exclusive_group(required=True)
    action.add_argument("--build",action="store_true")
    action.add_argument("--verify",action="store_true")
    args=parser.parse_args()
    dest=project_path(root,DEST)
    verify_v2(root,root/V2,root/FULL)
    if args.build and not dest.exists():
        with TemporaryDirectory(dir=dest.parent,prefix="v3_work_") as temp:
            stage=Path(temp)/VERSION
            lock=contents(root,stage)
            write_json(stage/"lock.json",lock)
            verify(root,stage)
            stage.rename(dest)
    verify(root,dest)
    print(sha256(dest/"lock.json"))
    print((dest/"dataset_card.md").read_text(encoding="utf-8"))


if __name__=="__main__":
    main()
