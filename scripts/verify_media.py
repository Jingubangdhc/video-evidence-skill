"""Decode the actual CFR preview. Check frame PTS and optionally compare decoded audio to the mux master."""
import argparse, hashlib, json, math, re, subprocess
from fractions import Fraction
from pathlib import Path

def probe(p,*args):
    o=subprocess.check_output(["ffprobe","-v","error",*args,"-of","json",str(p)])
    return json.loads(o)

def pcm_hash(p):
    cmd=["ffmpeg","-nostdin","-v","error","-xerror","-i",str(p),"-map","0:a:0","-c:a","pcm_s16le","-f","hash","-hash","sha256","-"]
    return subprocess.check_output(cmd).decode().strip()

def check(file,cut=None,master=None):
    issues=[]
    report=probe(file,"-show_entries","stream=index,codec_name,codec_type,width,height,pix_fmt,avg_frame_rate,sample_rate,channels,start_time,duration,nb_frames,color_space,color_range")
    video=next(x for x in report["streams"] if x["codec_type"]=="video")
    audio=next((x for x in report["streams"] if x["codec_type"]=="audio"),None)
    fps=Fraction(video["avg_frame_rate"])
    frames=probe(file,"-select_streams","v:0","-show_frames","-show_entries","frame=best_effort_timestamp_time")["frames"]
    t=[float(f["best_effort_timestamp_time"]) for f in frames]
    if cut:
        manifest=json.loads(cut.read_text(encoding="utf-8-sig"))
        fps=Fraction(manifest["fps"])
        if len(t)!=manifest["frames"]:issues.append("frame count")
    report["decoded_video_frames"]=len(t)
    err=max(abs(float(i/fps)-pt) for i,pt in enumerate(t))
    report["max_clock_error_ms"]=round(err*1000,4)
    if err>0.0001:issues.append("frame presentation time")
    if audio:
        if abs(float(audio["start_time"])-t[0])>.0001:issues.append("A/V start")
        if abs(float(audio["duration"])-float(len(t)/fps))>float(1/fps):issues.append("A/V duration")
        measure=subprocess.run(["ffmpeg","-nostdin","-hide_banner","-nostats","-xerror","-i",str(file),"-map","0:a:0","-af",
            "loudnorm=I=-14:TP=-1.5:LRA=10:print_format=json","-f","null","-"],capture_output=True,check=True)
        m=json.loads(re.findall(r'\{[^{}]+\}',measure.stderr.decode("utf8","replace"))[-1])
        report["decoded_audio"]={"integrated_LUFS":m["input_i"],"true_peak_dBTP":m["input_tp"],"LRA":m["input_lra"]}
        if float(m["input_tp"])>-1:issues.append("peak above -1 dBTP")
        if master:
            report["same_decoded_PCM16"]=pcm_hash(master)==pcm_hash(file)
            if not report["same_decoded_PCM16"]:issues.append("decoded samples differ from master")
    elif master:issues.append("missing audio")
    with file.open("rb") as fp:report["sha256"]=hashlib.file_digest(fp,"sha256").hexdigest()
    report["inspect"]=issues
    return report

def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("video",type=Path)
    parser.add_argument("--cut",type=Path,help="local cut.json for expected fps and frames")
    parser.add_argument("--master",type=Path,help="already encoded audio master expected to be copied verbatim")
    parser.add_argument("--out",type=Path)
    args=parser.parse_args()
    result=check(args.video,args.cut,args.master)
    payload=json.dumps(result,ensure_ascii=False,indent=2)
    if args.out:
        with args.out.open("x",encoding="utf8") as f:f.write(payload+"\n")
    print(payload)
    if result["inspect"]:raise SystemExit(2)

if __name__=="__main__":main()
