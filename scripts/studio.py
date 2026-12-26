"""Locate the two reference libraries or instantiate a private work copy. Standard library only."""
from pathlib import Path
import argparse, json, os, shutil, hashlib, re
from datetime import datetime,timezone

SKILL=Path(__file__).resolve().parents[1]
roots=json.loads((SKILL/"roots.json").read_text(encoding="utf8"))
BASE=Path(os.environ.get("KV_BASE",roots["base"])).resolve()
LIB=Path(os.environ.get("KV_COMPANION",roots["companion"])).resolve()
def inspect():
    paths={"目录":BASE/"目录.md","原则":BASE/"知识短片制作原则/原则与方法.md",
      "验收":BASE/"知识短片制作原则/验收清单.md","启动":BASE/"运行环境"/("run.cmd" if os.name=="nt" else "run"),
      "2D":BASE/"2D制作流程/引擎模板/2d/render/render.js","3D":BASE/"3D制作流程/引擎模板/render/render.js",
      "音乐":BASE/"背景音乐/_工具/music.py","审片":BASE/"预览审片/审片台/server.js",
      "专题索引":LIB/"KNOWLEDGE_INDEX.md","案例":LIB/"LEARNING_LOG.md",
      "抓图":LIB/"tools/evidence.cjs","时轴":LIB/"tools/timeline.py","分段":LIB/"tools/segments.py"}
    for i in range(1,8):
        found=list((LIB/"knowledge").glob(f"{i:02}-*/README.md"))
        paths[f"专题{i}"]=found[0] if len(found)==1 else None
    missing=[]
    for key,p in paths.items():
        ok=p and p.is_file()
        print("OK" if ok else "MISSING",key,p or "路径不唯一或不存在")
        if not ok:missing.append(key)
    if missing:raise SystemExit(2)

def new_project(path,engine):
    dest=path.resolve()
    if any(dest==s or s in dest.parents for s in (BASE,LIB,SKILL)):
        raise ValueError("请指定原库、历史项目、技能包之外的新目录")
    if dest.exists():raise FileExistsError(f"{dest} 已存在，不覆盖")
    source=BASE/(engine.upper()+"制作流程")/"引擎模板"
    src=source/"2d" if engine=="2d" else source
    if not (src/"render/render.js").is_file():raise FileNotFoundError(src)
    dest.mkdir(parents=True,exist_ok=False)
    engine_dir=dest/engine
    skip=[".git","_check","_segments","node_modules","__pycache__","*.mp4"]
    if engine=="2d":skip+=["G_1_demo.js","index.html","sfx.json"]
    shutil.copytree(src,engine_dir,ignore=shutil.ignore_patterns(*skip))
    for folder in ("raw","edit","audit"): (dest/folder).mkdir()
    if engine=="2d":
        shutil.copytree(source/"audio",dest/"audio",ignore=shutil.ignore_patterns(*skip))
        b=engine_dir/"build"
        shutil.copyfile(SKILL/"assets/lens.js",b/"F_evidence.js")
        head=b/"00_head.html"
        head.write_text(head.read_text(encoding="utf8").replace('<script src="people.js"></script>',""),encoding="utf8")
        p=b/"B_text.js"
        code,n=re.subn(r"const G=\[.*?\];", "const G=[];",p.read_text(encoding="utf8"),count=1,flags=re.S)
        if n!=1:raise ValueError("原库字幕表结构有变，请检查个片副本")
        p.write_text(code,encoding="utf8")
    ref={"source":str(source),"engine":engine,"created":datetime.now(timezone.utc).isoformat(),
        "renderer":hashlib.sha256((src/"render/render.js").read_bytes()).hexdigest()}
    (dest/"audit/origin.json").write_text(json.dumps(ref,ensure_ascii=False,indent=2),encoding="utf8")
    print("已复制",dest,"。尚未选音乐、创作场景或拼片。")

if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    sub=p.add_subparsers(dest="mode",required=True)
    sub.add_parser("doctor")
    add=sub.add_parser("new")
    add.add_argument("path",type=Path)
    add.add_argument("--engine",choices=["2d","3d"],default="2d")
    args=p.parse_args()
    if args.mode=="doctor":inspect()
    else:new_project(args.path,args.engine)
