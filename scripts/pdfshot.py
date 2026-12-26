"""Render one immutable PDF page. Find a text span in PDF coordinates, then visually review it."""
import argparse, hashlib, json, logging, math, re, subprocess
from datetime import datetime, timezone
from pathlib import Path
import pdfplumber

def digest(p):
    with p.open("rb") as stream:
        return hashlib.file_digest(stream,"sha256").hexdigest()

def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("pdf",type=Path)
    parser.add_argument("page",type=int,help="physical page, counted from 1")
    parser.add_argument("out",type=Path)
    parser.add_argument("--text",help="exact, unique text on this page")
    parser.add_argument("--dpi",type=int,default=216)
    parser.add_argument("--url",default="")
    args=parser.parse_args()
    logging.getLogger("pdfminer").setLevel(logging.ERROR)
    if args.page<1 or not 72<=args.dpi<=450:
        parser.error("页码或渲染精度超出允许范围")
    boxes=[]
    before=digest(args.pdf)
    with pdfplumber.open(args.pdf) as f:
        page=f.pages[args.page-1]
        if page.bbox[:2]!=(0,0) or page.rotation or page.width*page.height*(args.dpi/72)**2>50_000_000:
            raise ValueError("页面原点、方向或面积特殊，请单独渲染检查")
        if args.text:
            pattern=r"\s+".join(re.escape(x) for x in args.text.split())
            hits=page.search(pattern,regex=True,case=True)
            if len(hits)!=1:
                raise ValueError(f"找到 {len(hits)} 处，缩小到唯一短语。扫描件请省略 --text 后人工定位")
            rows=[]
            for ch in hits[0]["chars"]:
                if not ch["text"].strip():continue
                if not rows or abs(rows[-1][0]["top"]-ch["top"])>2: rows.append([])
                rows[-1].append(ch)
            for row in rows:
                l=min(c["x0"] for c in row)/page.width
                r=max(c["x1"] for c in row)/page.width
                t=min(c["top"] for c in row)/page.height
                b=max(c["bottom"] for c in row)/page.height
                if not 0<=l<r<=1 or not 0<=t<b<=1:raise ValueError("坐标异常，请人工检查")
                boxes.append(dict(x=l,y=t,w=r-l,h=b-t))
        size=[page.width,page.height]
    args.out.mkdir(parents=True,exist_ok=False)
    dst=args.out/"page.png"
    subprocess.run(["pdftoppm","-f",str(args.page),"-l",str(args.page),"-r",str(args.dpi),
        "-singlefile","-png",str(args.pdf.resolve()),str(dst.with_suffix(""))],check=True)
    if digest(args.pdf)!=before:raise ValueError("原件已变化")
    record=dict(source=args.url or args.pdf.name,mode="pdf",page=args.page,pagePoints=size,dpi=args.dpi,
        archiveSha256=before,phrase=args.text,boxes=boxes,verification="text layer only, visually inspect actual ink",
        image=dst.name,sha256=digest(dst),captured=datetime.now(timezone.utc).isoformat())
    (args.out/"proof.json").write_text(json.dumps(record,ensure_ascii=False,indent=2),encoding="utf8")
    print(json.dumps(record,ensure_ascii=False))
if __name__=="__main__":main()
