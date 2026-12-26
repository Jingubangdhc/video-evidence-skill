"""Make a time-coded video contact book. Select candidate frames, never descriptions."""
import argparse, csv, json, math, re, subprocess, sys
from pathlib import Path
from cut import digest, require

MOVIES={'.mp4','.mov','.webm','.mkv','.mts','.m2ts','.m4v','.avi','.mxf','.ts','.mpg','.mpeg','.wmv'}
def probe(path):
    result=subprocess.run(["ffprobe","-v","error","-protocol_whitelist","file,pipe","-show_streams","-show_format","-of","json",
                           str(path)],capture_output=True,check=True)
    return json.loads(result.stdout)

def video(p):
    v=next((s for s in p['streams'] if s['codec_type']=='video' and not s.get('disposition',{}).get('attached_pic')),None)
    require(v,'没有可用视频流')
    return v

def duration(meta,stream):
    for value in [stream.get('duration'),meta.get('format',{}).get('duration')]:
        if value not in (None,'N/A'):
            return float(value)

def safe(s):
    s=str(s)
    return "'"+s if s.lstrip().startswith(('=','+','@','-')) else s

def collect(p,out,opts):
    meta=probe(p)
    v=video(meta)
    font=opts.font.resolve().as_posix().replace(':',r'\:')
    require("'" not in font,'字体路径不能含单引号')
    dur=duration(meta,v)
    require(dur is None or opts.start<dur,'检索起点超出视频')
    times=[]
    # Measure changes on a small image. The periodic sample remains on fades and long takes.
    filt=(f"select='isnan(prev_selected_t)+gt(floor(t*{opts.sample}+0.000001),"
          f"floor(prev_selected_t*{opts.sample}+0.000001))',"
          "scale=320:180:force_original_aspect_ratio=decrease,"
          "pad=320:180:(ow-iw)/2:(oh-ih)/2,setsar=1,"
          f"select='isnan(prev_selected_t)+gte(t-prev_selected_t,{opts.step}-0.00001)+"
          f"gt(scene,{opts.scene})*gte(t-prev_selected_t,0.4)',"
          f"settb=AVTB,setpts=PTS+{opts.start}/TB,showinfo,"
          f"drawtext=fontfile='{font}':text='%{{pts\\:hms}}':x=6:y=h-th-6:"
          "box=1:boxborderw=3:fontcolor=white:boxcolor=black@0.76:fontsize=16,"
          "tile=4x4:padding=2:color=black")
    cmd=['ffmpeg','-hide_banner','-nostdin','-nostats','-n','-xerror','-protocol_whitelist','file,pipe','-ss',str(opts.start)]
    if opts.stop is not None:cmd+=['-t',str(opts.stop-opts.start)]
    cmd+=['-i',str(p),'-map',f'0:{v["index"]}','-an','-vf',filt,'-fps_mode','passthrough',
          '-q:v','3','page-%04d.jpg']
    with (out/'index.log').open('w',encoding='utf8') as log:
        rc=subprocess.run(cmd,stdout=subprocess.DEVNULL,stderr=log,cwd=out).returncode
    with (out/'index.log').open(encoding='utf8',errors='replace') as log:
        for line in log:
            if 'showinfo' in line and (m:=re.search(r'pts:\s*(-?\d+)',line)):
                times.append(int(m[1])/1_000_000)
    count=len(list(out.glob("page-*.jpg")))
    require(not rc and times and count==math.ceil(len(times)/16),f'索引不完整，详见 {out}/index.log')
    (out/'index.log').unlink()
    return [v['codec_name'],v['width'],v['height'],v.get('avg_frame_rate'),dur,
            sum(s['codec_type']=='audio' for s in meta['streams']),count,digest(p)],times

def main():
    a=argparse.ArgumentParser(description=__doc__)
    a.add_argument('source',type=Path)
    a.add_argument('out',type=Path,help='new directory outside the source folder')
    a.add_argument('--step',type=float,default=5,help='maximum gap in seconds')
    a.add_argument('--sample',type=int,default=5,help='observation frames per second')
    a.add_argument('--scene',type=float,default=.28)
    a.add_argument('--start',type=float,default=0)
    a.add_argument('--stop',type=float)
    a.add_argument('--font',type=Path,default=Path('C:/Windows/Fonts/consolab.ttf'))
    o=a.parse_args()
    src,out=o.source.resolve(strict=True),o.out.resolve()
    require(o.font.is_file(),'请用 --font 指定现有等宽字体')
    require(out!=src and src not in out.parents and not out.exists(),'请在素材目录外指定全新输出目录')
    require(1<=o.sample<=120 and 0<=o.scene<=1 and 0<o.step<1e6 and 0<=o.start<1e7
            and (o.stop is None or o.start<o.stop<1e7),'请检查时间、采样或阈值')
    paths=[src] if src.is_file() else sorted(p for p in src.rglob('*')
              if p.is_file() and p.suffix.lower() in MOVIES and src in p.resolve().parents)
    require(paths,'没有找到视频')
    out.mkdir(parents=True)
    errors=[]
    with (out/'catalog.tsv').open('x',encoding='utf-8-sig',newline='') as c,(out/'marks.tsv').open('x',encoding='utf-8-sig',newline='') as m:
        catalog,marks=(csv.writer(f,delimiter='\t') for f in [c,m])
        catalog.writerow('编号 原片 编码 宽 高 平均帧率 时长秒 音频流数 页数 SHA256'.split())
        marks.writerow('编号 候选秒 联系表 格位 主体 版本 景别 动作 运动方向 人声或音乐 可用范围 备注'.split())
        for j,p in enumerate(paths,1):
            k=f'V{j:03d}'
            folder=out/k
            folder.mkdir()
            try:
                desc,times=collect(p,folder,o)
                catalog.writerow([k,safe(p.name if src.is_file() else p.relative_to(src)),*desc])
                for n,t in enumerate(times):
                    marks.writerow([k,f'{t:.4f}',f'{k}/page-{n//16+1:04d}.jpg',n%16+1]+['']*8)
                print(k,p.name,len(times),'个候选帧',flush=True)
            except (ValueError,OSError,subprocess.CalledProcessError) as ex:
                errors.append(f'{k} {p} {ex}')
                print(errors[-1],file=sys.stderr)
    if errors:
        (out/'failed.txt').write_text('\n'.join(errors),encoding='utf8')
        raise SystemExit(2)
if __name__=='__main__':
    try:main()
    except (OSError,ValueError,KeyError) as err:sys.exit(str(err))
