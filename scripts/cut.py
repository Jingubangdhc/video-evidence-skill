"""Check a local evidence edit, optionally emit frame links for Canvas and a review table."""
import argparse, hashlib, json, math, os, sys
from pathlib import Path
from decimal import Decimal

def require(ok, msg):
    if not ok: raise ValueError(msg)

def digest(file):
    with file.open("rb") as stream:
        return hashlib.file_digest(stream,"sha256").hexdigest()

def load(path):
    def unique(items):
        d={}
        for key,value in items:
            require(key not in d,"重复键 "+key)
            d[key]=value
        return d
    return json.loads(path.read_text(encoding="utf-8-sig"),object_pairs_hook=unique,
        parse_constant=lambda c: (_ for _ in ()).throw(ValueError(c)))

def fields(record,keys,where):
    for k in keys.split():
        require(isinstance(record.get(k),str) and record[k].strip(),f"{where} 缺少 {k}")

def refs(ids,db,where,allow_empty=False):
    require(isinstance(ids,list) and (ids or allow_empty),f"{where} 缺少引用列表")
    for key in ids:require(key in db,f"{where} 引用不存在 {key}")

def window(shot,fps):
    start,end=shot["start"],shot["end"]
    for a,b in shot.get("read",[])+shot.get("block",[]):
        require(type(a)==type(b)==int and start<=a<b<=end,shot["id"]+" 阅读区间超界")
    if not shot.get("read"):return None
    start=max(a for a,b in shot["read"])
    end=min(b for a,b in shot["read"])
    best=0
    for a,b in sorted(shot.get("block",[])):
        if b<=start or a>=end:continue
        best=max(best,a-start)
        start=max(start,b)
    return max(best,end-start)/fps

def check(file,release=False):
    data=load(file)
    root=file.resolve().parent
    def source_file(rel):
        p=(root/rel).resolve()
        require(not Path(rel).is_absolute() and root in p.parents and p.is_file(),f"丢失或越界 {rel}")
        return p
    files={}
    def register(rel):
        p=source_file(rel)
        k=p.relative_to(root).as_posix()
        if k not in files:files[k]=digest(p)
        return p
    register(file.name)
    warnings=[]
    fps,total=data["fps"],data["frames"]
    require(all(type(i)==int and i>0 for i in (fps,total)), "帧率和总帧数须为正整数")
    sources,claims,shots=data["sources"],data["claims"],data["shots"]
    require(isinstance(sources,dict) and isinstance(claims,dict) and isinstance(shots,list) and shots,"缺少素材、断言或片段")
    proofs={}
    for k,s in sources.items():
        fields(s,"url where credit use rights",k)
        require(s["use"] in ("review","cleared","research"),k+" 使用范围无效")
        for rel in s.get("files",[]):register(rel)
        for rel in s.get("proofs",[]):
            meta_path=register(rel)
            m=load(meta_path)
            img=register((Path(rel).parent/m["image"]).as_posix())
            require(digest(img)==m["sha256"],k+" 截图指纹变化")
            if m.get("context"):
                ctx=register((Path(rel).parent/m["context"]).as_posix())
                require(digest(ctx)==m["contextSha256"],k+" 上下文指纹变化")
            if m.get("archiveSha256"):
                require(any(digest(source_file(r))==m["archiveSha256"] for r in s.get("files",[])),k+" 原件与截图不符")
            require(s["url"] in (m.get("source"),m.get("requested")),k+" 出处不一致")
            for q in m["boxes"]:
                require(all(isinstance(q[a],(int,float)) and math.isfinite(q[a]) for a in "xywh")
                    and min(q["x"],q["y"])>=0 and min(q["w"],q["h"])>0 and q["x"]+q["w"]<=1.001 and q["y"]+q["h"]<=1.001,k+" 高亮超出原图")
            proofs[rel]={a:m.get(a) for a in ["boxes","phrase","mode","page","image"]}
    for k,c in claims.items():
        fields(c,"text kind limit",k)
        require(c["kind"] in ("observed","reported","study","inference","calculation","model"),k+" 断言类型无效")
        refs(c["sources"],sources,k)
        if c["kind"]=="study":fields(c,"design population outcome uncertainty",k)
        if "value" in c:
            fields(c,"unit",k)
            require(Decimal(str(c["value"])).is_finite(),k+" 非有限数")
        if c["kind"]=="calculation":
            fields(c,"op unit basis",k)
            refs(c["inputs"],claims,k)
            ai,bi=c["inputs"]
            a,b=claims[ai],claims[bi]
            require(a["unit"]==b["unit"],k+" 输入单位不同")
            x,y=Decimal(str(a["value"])),Decimal(str(b["value"]))
            op=c["op"]
            require(set(a["sources"]+b["sources"]).issubset(c["sources"]),k+" 未列齐计算输入的来源")
            if op=="delta":v,u=x-y,"个百分点" if a["unit"] in ("%","％") else a["unit"]
            elif op=="ratio":v,u=x/y,"倍"
            elif op=="growth":
                require(y>0,k+" 基期非正，改用差值或另核口径")
                v,u=100*(x-y)/y,"%"
            else:raise ValueError(k+" 未知运算")
            places=c.get("places",2)
            require(type(places)==int and 0<=places<=12 and c["unit"]==u and round(v,places)==Decimal(str(c["value"])),k+" 复算失败")
    done={}
    def visit(key,trail):
        if key in done:return done[key]
        require(key not in trail,"计算循环 "+key)
        requires_qualifier=claims[key]["kind"] in ("model","inference")
        if claims[key]["kind"]=="calculation":
            children=[visit(child,trail|{key}) for child in claims[key]["inputs"]]
            requires_qualifier=any(children)
        done[key]=requires_qualifier
        return requires_qualifier
    for k in claims:visit(k,set())
    table=["镜头\t入帧\t出帧不含\t起秒\t断言\t画面来源\t动作\t视线交接\t声音\t最长共同可读秒"]
    ids=set()
    prev=0
    for s in shots:
        fields(s,"id action carry sound","shot")
        k=s["id"]
        require(k not in ids,f"重复镜头 {k}")
        ids.add(k)
        a,b=s["start"],s["end"]
        require(type(a)==type(b)==int and a==prev and a<b<=total,k+" 主轨重叠、缺口或越界")
        prev=b
        refs(s["claims"],claims,k,True)
        refs(s["visuals"],sources,k,True)
        if not s["claims"]:fields(s,"purpose",k)
        for ref in s["visuals"]:
            asset=sources[ref]
            require(asset["use"]!="research", k+" 资料仅供研究 "+ref)
            require(asset.get("files") or asset.get("proofs"),k+" 无本地出镜素材 "+ref)
            if asset["use"]=="review":
                require(not release,k+" 发布前先核实许可 "+ref)
                warnings.append(k+" 仅限预览 "+ref)
        if any(done[i] for i in s["claims"]):
            fields(s,"qualifier",k)
        stable=window(s,fps)
        if stable is not None and (not stable or stable<s.get("need",0)):
            warnings.append(f"{k} 连续共同阅读机会 {stable:.3f}s，请原速检查")
        table.append("\t".join(str(x).replace("\t"," ").replace("\n"," ") for x in
            [k,a,b,f"{a/fps:.3f}",",".join(s["claims"]),",".join(s["visuals"]),s["action"],s["carry"],s["sound"],"" if stable is None else f"{stable:.3f}"]))
    require(prev==total,"主轨没有覆盖全片")
    return data,proofs,files,warnings,"\n".join(table)+"\n"

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("file",type=Path)
    p.add_argument("--release",action="store_true",help="Reject review-only visual material")
    p.add_argument("--js",type=Path)
    p.add_argument("--table",type=Path)
    group=p.add_mutually_exclusive_group()
    group.add_argument("--seal",type=Path)
    group.add_argument("--verify",type=Path)
    a=p.parse_args()
    d,proofs,files,warnings,table=check(a.file,a.release)
    if a.verify:
        old=load(a.verify)
        require(old==files,"相对存档有变化 "+", ".join(sorted(k for k in set(old)|set(files) if old.get(k)!=files.get(k))))
    outputs=[t.resolve() for t in (a.seal,a.js,a.table) if t]
    deny={(a.file.resolve().parent/k).resolve() for k in files}
    if a.verify:deny.add(a.verify.resolve())
    require(not (deny & set(outputs)) and len(outputs)==len(set(outputs)),"输出和输入重名")
    if a.seal:
        with a.seal.open("x",encoding="utf8") as fp:json.dump(files,fp,ensure_ascii=False,indent=2)
    if a.js:
        payload=json.dumps(dict(**d,proof=proofs),ensure_ascii=False).replace("<","\\u003c")
        a.js.write_text("globalThis.CUT="+payload+";\n",encoding="utf8")
    if a.table:a.table.write_text(table,encoding="utf-8-sig")
    for w in warnings:print("注意",w)
    print(f"结构与文件检查完成，{len(d['shots'])} 段，{len(d['claims'])} 条断言，{len(files)} 项指纹。事实、授权和审美须另核。")
if __name__=="__main__":
    try:main()
    except (OSError,KeyError,TypeError,ValueError,ArithmeticError) as exc:sys.exit("检查未通过 "+str(exc))
