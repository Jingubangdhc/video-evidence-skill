"""Edit long local video sources by source seconds and program frames. No raw sound by default."""
import argparse, csv, hashlib, json, math, os, shutil, subprocess, sys, tempfile
from pathlib import Path
from cut import check as evidence, digest, load, require
from rushes import probe, video, duration, safe
from verify_media import check as decode

FF=['ffmpeg','-nostdin','-v','error','-xerror','-n']
LOCAL=['-protocol_whitelist','file,pipe']
def write(p,v):
    with p.open('x',encoding='utf8') as f:json.dump(v,f,ensure_ascii=False,indent=2)

def num(x):
    return type(x) in (int,float) and math.isfinite(x)

def compile_edit(file,release=False,seal=None):
    root=file.resolve().parent
    d,_,files,warnings,table=evidence(file,release)
    if seal:require(load(seal)==files,'与指定版本指纹不符，请确认选片、素材和版本')
    cfg=d['mix']
    require(set(cfg)<={'canvas','master','titles','overlay'},'未知 mix 参数')
    W,H=cfg['canvas']
    F=d['fps']
    require(F<=120 and all(type(q)==int and 16<=q<=8192 and q%2==0 for q in [W,H]),'输出帧率或尺寸无效')
    meta={}
    def resolve(k,name=None):
        s=d['sources'][k]
        choices=s.get('files',[])
        require(choices and (name in choices if name is not None else len(choices)==1),f'{k} 请选择已登记的唯一文件')
        require(s['use']!='research' and (not release or s['use']=='cleared'),k+' 用途不符')
        rel=(root/(name or choices[0])).resolve().relative_to(root).as_posix()
        return rel,files[rel]
    def info(rel):
        if rel not in meta:meta[rel]=probe(root/rel)
        return meta[rel]
    tracks={}
    seconds=d['frames']/F
    for key in ['master','titles','overlay']:
        if key not in cfg:continue
        k=cfg[key]
        rel,_=resolve(k)
        tracks[key]=root/rel
        if d['sources'][k]['use']=='review':warnings.append(key+' 仅限预览 '+k)
        if key=='titles':
            require(rel.lower().endswith('.ass'),'字幕请用 UTF-8 ASS 文件')
            (root/rel).read_text(encoding='utf-8-sig')
            continue
        m=info(rel)
        if key=='master':
            st=next((s for s in m['streams'] if s['codec_type']=='audio'),None)
            require(st,'母带缺音轨')
        else:
            st=video(m)
            require(st['index']==0 and st['width']==W and st['height']==H and
                    st['pix_fmt'].startswith(('argb','rgba','bgra','abgr','yuva','gbrap')),'透明动效层须同尺寸且有可解码的 Alpha')
        length=duration(m,st)
        require(length and abs(length-seconds)<=1/F+.001,f'{key} 与成片长度不符')
        require(abs(float(st.get('start_time',0)))<1/F,f'{key} 起点不在零')
    plan=[]
    for s in d['shots']:
        sid=s['id']
        clips=s['clips']
        mode=s.get('layout','single')
        require(mode in ('single','lr','tb') and len(clips)==(1 if mode=='single' else 2),sid+' 检查布局与素材个数')
        w,h=W//(2 if mode=='lr' else 1),H//(2 if mode=='tb' else 1)
        require(w%2==h%2==0,sid+' 分屏后每格宽高须为偶数')
        require(set(s['visuals'])=={c['src'] for c in clips},sid+' 画面声明与实际剪入的来源不一致')
        n=s['end']-s['start']
        parts=[]
        for c in clips:
            require(set(c)<={'src','file','in','out','subject','fit','focus','note'},sid+' 有未知剪辑参数。本工具只做原速截取')
            src=c['src']
            source=d['sources'][src]
            if 'subject' in source or 'subject' in c:
                require(c.get('subject') and c['subject']==source.get('subject'),sid+' 主体或版本标签不符')
            rel,sha=resolve(src,c.get('file'))
            m=info(rel)
            v=video(m)
            require(v.get('color_transfer') not in ('arib-std-b67','smpte2084'),sid+' HDR 素材请先在副本正确转换为 SDR')
            require(v.get('sample_aspect_ratio','1:1') in ('1:1','0:1','N/A'),sid+' 先将非方像素转为方像素')
            t=c['in']
            require(num(t) and t>=0,sid+' 入点无效')
            end=t+n/F
            if 'out' in c:require(num(c['out']) and abs(c['out']-end)<.001,sid+' 源出点与节目时长不符')
            lim=duration(m,v)
            require(lim is None or end<=lim+.002,sid+' 选段超出原片 '+src)
            fit=c.get('fit','contain')
            xy=c.get('focus',[.5,.5])
            require(fit in ('contain','cover') and len(xy)==2 and all(num(i) and 0<=i<=1 for i in xy),sid+' 构图无效')
            require(fit=='cover' or 'focus' not in c,sid+' focus 用于 cover 裁剪')
            parts.append(dict(src=src,file=rel,sha=sha,stream=v['index'],subject=c.get('subject',''),
                              offset=t,until=round(end,8),fit=fit,focus=xy,note=c.get('note','')))
        plan.append(dict(id=sid,start=s['start'],frames=n,size=[w,h],layout=mode,clips=parts))
    return d,plan,files,tracks,sorted(set(warnings)),table

def count(p):
    info=subprocess.check_output(['ffprobe','-v','error','-select_streams','v:0','-show_entries','stream=nb_frames',
                                  '-of','csv=p=0',str(p)])
    return int(info.strip())

def segment(root,cache,plan,F,salt):
    n=plan['frames']
    w,h=plan['size']
    keydata=[salt,F,n,w,h,plan['layout'],[{k:c[k] for k in ['sha','stream','offset','fit','focus']} for c in plan['clips']]]
    key=hashlib.sha256(json.dumps(keydata,sort_keys=True).encode()).hexdigest()
    final,record=cache/(key+'.mp4'),cache/(key+'.json')
    if final.is_file() and record.is_file():
        try:
            if load(record)=={'sha256':digest(final),'frames':n} and count(final)==n:return final,True
        except (ValueError,OSError,subprocess.CalledProcessError):pass
    cmd=FF.copy()
    filters=[]
    for j,c in enumerate(plan['clips']):
        cmd += LOCAL+['-ss',f"{c['offset']:.8f}",'-t',f'{n/F+.4:.8f}','-i',str(root/c['file'])]
        x,y=c['focus']
        if c['fit']=='contain':
            place=f'scale={w}:{h}:force_original_aspect_ratio=decrease:force_divisible_by=2,pad={w}:{h}:(ow-iw)/2:(oh-ih)/2:color=black'
        else:
            place=(f'scale={w}:{h}:force_original_aspect_ratio=increase:force_divisible_by=2,'
                   f'crop={w}:{h}:(iw-ow)*{x:.8f}:(ih-oh)*{y:.8f}')
        filters.append(f"[{j}:{c['stream']}]fps=fps={F}:start_time=0:round=near,trim=end_frame={n},"
                       f"settb=1/{F},setpts=N,{place},setsar=1,format=yuv420p[p{j}]")
    out='[p0]'
    if len(filters)==2:
        op='hstack' if plan['layout']=='lr' else 'vstack'
        filters.append('[p0][p1]'+op+'=inputs=2:shortest=1[v]')
        out='[v]'
    with tempfile.TemporaryDirectory(dir=cache) as tmp:
        path=Path(tmp)/'seg.mp4'
        cmd+=['-filter_complex',';'.join(filters),'-map',out,'-an','-map_metadata','-1',
              '-c:v','libx264','-preset','veryfast','-crf','15','-bf','0','-pix_fmt','yuv420p',
              '-fps_mode','passthrough','-video_track_timescale',str(F*1000),str(path)]
        subprocess.run(cmd,check=True)
        require(count(path)==n,plan['id']+' 原片可解码帧不足，无法凑足切点')
        meta=Path(tmp)/'seg.json'
        write(meta,{'sha256':digest(path),'frames':n})
        os.replace(path,final)
        os.replace(meta,record)
    return final,False

def build(file,out,release=False,seal=None):
    root=file.resolve().parent
    d,plan,files,tracks,warnings,table=compile_edit(file,release,seal)
    F=d['fps']
    for w in warnings:print('注意',w)
    if not out:
        print('计划检查通过',len(plan),'段。尚未渲染。')
        return
    out=out.resolve()
    cache=root/'.mix-cache'
    require(not out.exists() and cache.resolve() not in out.parents and out!=cache,'使用全新交付目录，勿覆盖或写入缓存')
    require(cache.resolve()==cache,'缓存目录不能重定向到外部')
    cache.mkdir(exist_ok=True)
    out.parent.mkdir(parents=True,exist_ok=True)
    salt=[digest(Path(__file__)),subprocess.check_output(['ffmpeg','-version']).splitlines()[0].decode()]
    seq=[]
    reused=0
    for p in plan:
        path,hit=segment(root,cache,p,F,salt)
        reused+=int(hit)
        seq.append(path)
        p['cache_hit']=hit
        p['segment']=path.name
        print(p['id'],'复用' if hit else '新剪',p['frames'],'帧',flush=True)
    with tempfile.TemporaryDirectory(dir=out.parent) as tmp:
        stage=Path(tmp)/'edit'
        stage.mkdir()
        # List contains only generated ASCII keys. All sources are local and previously checked.
        fd,lst=tempfile.mkstemp(dir=cache,suffix='.ffconcat')
        try:
            with os.fdopen(fd,'w',encoding='ascii') as f:
                f.write('ffconcat version 1.0\n'+''.join('file '+p.name+'\n' for p in seq))
            cmd=FF+['-f','concat','-safe','1','-i',lst]
            graph=f'[0:v:0]settb=1/{F},setpts=N'
            ai=1
            if 'overlay' in tracks:
                cmd+=LOCAL+['-i',str(tracks['overlay'])]
                graph+=f'[main];[1:v:0]fps={F},settb=1/{F},setpts=N[fx];[main][fx]overlay=shortest=1:format=auto'
                ai+=1
            if 'titles' in tracks:
                shutil.copyfile(tracks['titles'],Path(tmp)/'marks.ass')
                graph+=',ass=marks.ass'
            if 'master' in tracks:cmd+=LOCAL+['-i',str(tracks['master'])]
            cmd+=['-filter_complex',graph+',format=yuv420p[out]','-map','[out]']
            if 'master' in tracks:
                cmd+=['-map',f'{ai}:a:0','-c:a','aac','-b:a','256k','-ar','48000','-ac','2']
            else:cmd+=['-an']
            mp4=stage/'preview.mp4'
            cmd+=['-map_metadata','-1','-c:v','libx264','-crf','16','-preset','veryfast','-pix_fmt','yuv420p',
                  '-fps_mode','passthrough','-video_track_timescale',str(F*1000),'-movflags','+faststart',str(mp4)]
            subprocess.run(cmd,cwd=tmp,check=True)
        finally:Path(lst).unlink(missing_ok=True)
        result=decode(mp4,file)
        require(not result['inspect'],'实际解码未过 '+str(result['inspect']))
        require(any(s['codec_type']=='audio' for s in result['streams'])==('master' in tracks),'输出音轨不符')
        for rel,sha in files.items():require(digest(root/rel)==sha,'渲染期间输入发生变化 '+rel)
        write(stage/'verify.json',result)
        write(stage/'manifest.json',files)
        write(stage/'edits.json',dict(fps=F,shots=plan,tracks=d['mix'],warnings=warnings,reused=reused))
        (stage/'shots.tsv').write_text(table,encoding='utf-8-sig')
        with (stage/'clips.tsv').open('x',encoding='utf-8-sig',newline='') as fp:
            wr=csv.writer(fp,delimiter='\t')
            wr.writerow('段 节目入帧 节目出帧不含 布局 格 主体 来源 文件 原片入秒 原片出秒不含 适配 裁剪位置 选段说明'.split())
            for p in plan:
                for j,c in enumerate(p['clips'],1):
                    wr.writerow(map(safe,[p['id'],p['start'],p['start']+p['frames'],p['layout'],j,
                                  c['subject'],c['src'],c['file'],c['offset'],c['until'],c['fit'],c['focus'],c['note']]))
        shutil.copyfile(file,stage/'cut.snapshot.json')
        stage.rename(out)
    print(out/'preview.mp4',f'{reused}/{len(seq)} 段复用。', '使用指定母带' if 'master' in tracks else '静音预览')

def main():
    a=argparse.ArgumentParser(description=__doc__)
    a.add_argument('file',type=Path)
    a.add_argument('--out',type=Path,help='new version directory. Omit to preflight only')
    a.add_argument('--release',action='store_true',help='check declared usage only, never publish')
    a.add_argument('--verify',type=Path,help='verify against cut.py seal or an earlier manifest.json')
    x=a.parse_args()
    build(x.file.resolve(),x.out,x.release,x.verify)
if __name__=='__main__':
    try:main()
    except (KeyError,TypeError,ValueError,ArithmeticError,OSError,subprocess.CalledProcessError) as err:
        sys.exit('混剪检查未通过 '+str(err))
