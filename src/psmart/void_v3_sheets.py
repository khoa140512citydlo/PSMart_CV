"""Render unclassified source Void contacts for V3. No predictions or old groups on these sheets."""
from collections import defaultdict
from pathlib import Path
import argparse
import json
import math
from .bootstrap import configure, project_path
from .build_public_v0 import read_csv, sha256, write_json

V2 = Path("data/processed/policenta_void_g1_g5_v2")
WORK = Path("data/working/label_review/policenta_v3")
EXAMPLES = ["P254", "P020", "P203", "P209", "P251", "P350", "P604", "P742"]


def square(image, coords, side):
    from PIL import Image, ImageDraw
    x0, y0, x1, y1 = coords
    # Include adjacent facings; do not draw inside narrow boxes.
    width = max(62, 2.15 * max(x1-x0, y1-y0))
    cx, cy = (x0+x1)/2, (y0+y1)/2
    width = min(image.width, width)
    x = max(0, min(image.width-width, cx-width/2))
    y = max(0, min(image.height-width, cy-width/2))
    crop = image.resize((side,side),Image.Resampling.LANCZOS,box=(x,y,x+width,y+width))
    r = [round((v-(x if i%2==0 else y))*side/width) for i,v in enumerate(coords)]
    draw = ImageDraw.Draw(crop)
    for pad, color in ((2, "#002220"),(1,"#29fffb")):
        draw.rectangle([r[0]-pad,r[1]-pad,r[2]+pad,r[3]+pad],outline=color)
    return crop


def contact(dataset, manifest, grouped, codes, side=128, columns=10):
    from PIL import Image, ImageDraw, ImageFont
    font = ImageFont.truetype("arialbd.ttf", max(13,side//10))
    rows = []
    for code in codes:
        row = manifest[code]
        with Image.open(dataset/row["image_path"]) as file:
            image = file.convert("RGB")
        regions = grouped[code]
        lines = max(1,math.ceil(len(regions)/columns))
        step = side+3
        panel = Image.new("RGB", ((columns+1)*step, lines*step+2), "#0e151f" if len(rows)%2==0 else "#253344")
        draw = ImageDraw.Draw(panel)
        panel.paste(image.resize((side,side)), (0,1))
        draw.rectangle([0,1,side-1,18],fill="#031115")
        draw.text((4,1),f"{code} ({len(regions)})",font=font,fill="white")
        for i,src in enumerate(regions):
            rect = [c*(image.width if j%2==0 else image.height) for j,c in enumerate(json.loads(src["bounds_xyxy"]))]
            x,y = (1+i%columns)*step, (i//columns)*step+1
            panel.paste(square(image,rect,side), (x,y))
            draw.rectangle((x,y,x+23,y+17),fill="#082326")
            draw.text((x+2,y),str(src["source_line"]),font=font,fill="#fff082")
        rows.append(panel)
    sheet = Image.new("RGB",(rows[0].width,sum(p.height for p in rows)))
    top=0
    for row in rows:
        sheet.paste(row,(0,top))
        top+=row.height
    return sheet


def main():
    root = configure()
    from PIL import Image
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--examples",action="store_true")
    parser.add_argument("--extra",nargs="+")
    parser.add_argument("--name",default="closeup")
    args=parser.parse_args()
    dataset=project_path(root,V2)
    work=project_path(root,WORK)
    work.mkdir(exist_ok=True,parents=True)
    manifest = {r["code"]:r for r in read_csv(dataset/"manifest.csv")}
    grouped=defaultdict(list)
    for src in read_csv(dataset/"nhan_theo_void.csv"):
        grouped[src["code"]].append({key:src[key] for key in ("source_line","bounds_xyxy")})
    for code, items in grouped.items():
        items.sort(key=lambda item:int(item["source_line"]))
        if len(items)!=int(manifest[code]["source_voids"]):
            raise ValueError(code)
    if args.examples or args.extra:
        dest=project_path(root,work/("examples.jpg" if args.examples else args.name+".jpg"))
        if dest.exists():
            raise FileExistsError(dest)
        contact(dataset,manifest,grouped,args.extra or EXAMPLES,172,8).save(dest,quality=95)
        return
    directory=work/"blind"
    directory.mkdir(exist_ok=True)
    plan={}
    for prefix,limit in (("P",991),("H",54)):
        for start in range(1,limit+1,10):
            key=f"{prefix}{start:03}"
            codes=[f"{prefix}{i:03}" for i in range(start,min(limit+1,start+10))]
            # Keep the split between P879 and P880 isolated on the test boundary.
            if start==871:
                codes=codes[:-1]
            if start==881:
                codes.insert(0,"P880")
            output=directory/(key+".jpg")
            if not output.exists():
                contact(dataset,manifest,grouped,codes,120).save(output,quality=94)
            with Image.open(output) as im:
                im.verify()
            plan[key]={"codes": {code:len(grouped[code]) for code in codes},"sha256":sha256(output)}
    if sum(sum(p["codes"].values()) for p in plan.values())!=7057:
        raise ValueError("Contact inventory is incomplete")
    write_json(work/"sheets.json",plan)
    print(len(plan), "contact sheets, 7057 source lines")


if __name__=="__main__":
    main()
