import subprocess, sys, json, os
from pathlib import Path
ROOT=Path(getattr(sys,'_MEIPASS',Path(__file__).parent))
def binary(name):
    p=ROOT/'bin'/(name+'.exe')
    return str(p) if p.exists() else name

def probe(path):
    p=subprocess.run([binary('ffprobe'),'-v','error','-show_format','-show_streams','-of','json',path],capture_output=True,text=True,check=True)
    d=json.loads(p.stdout)
    if not any(s['codec_type']=='video' for s in d['streams']): raise ValueError('Select a video file.')
    return float(d['format']['duration']),any(s['codec_type']=='audio' for s in d['streams'])

def command(clip,out,w,h,fit,look):
    duration=clip['end']-clip['start']; speed=clip['speed']
    vf=f'scale={w}:{h}:force_original_aspect_ratio={"increase" if fit=="Fill" else "decrease"}:force_divisible_by=2,'
    vf+=f'crop={w}:{h}' if fit=='Fill' else f'pad={w}:{h}:(ow-iw)/2:(oh-ih)/2'
    vf+=',setsar=1'
    if look=='Monochrome': vf+=',hue=s=0'
    if look=='Vivid': vf+=',eq=saturation=1.35:contrast=1.08'
    if look=='Warm': vf+=',colorbalance=rs=.08:bs=-.06'
    vf+=f',setpts=PTS/{speed},fps=30,format=yuv420p'
    args=[binary('ffmpeg'),'-hide_banner','-nostdin','-y','-ss',str(clip['start']),'-i',clip['path']]
    if not clip['audio']: args+=['-f','lavfi','-i','anullsrc=r=48000:cl=stereo']
    args+=['-map','0:v:0','-map','0:a:0' if clip['audio'] else '1:a:0','-vf',vf,'-af',f'atempo={speed},apad','-t',str(duration/speed),'-c:v','libx264','-preset','veryfast','-crf','20','-c:a','aac','-ar','48000','-ac','2','-movflags','+faststart',str(out)]
    return args
