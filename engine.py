import subprocess, sys, json, os
from pathlib import Path
ROOT=Path(getattr(sys,'_MEIPASS',Path(__file__).parent))
def binary(name):
    p=ROOT/'bin'/(name+'.exe')
    return str(p) if p.exists() else name

def probe(path):
    # Explicit stdin is required in PyInstaller windowed Windows builds,
    # where sys.stdin/stdout/stderr can all be None.
    try:
        p = subprocess.run(
            [binary('ffprobe'), '-v', 'error', '-show_format',
             '-show_streams', '-of', 'json', str(path)],
            stdin=subprocess.DEVNULL, stdout=subprocess.PIPE,
            stderr=subprocess.PIPE, encoding='utf-8', errors='replace',
            creationflags=getattr(subprocess, 'CREATE_NO_WINDOW', 0))
    except OSError as exc:
        raise ValueError(f'Could not launch FFprobe: {exc}') from exc
    if p.returncode or not p.stdout or not p.stdout.strip():
        raise ValueError(f'FFprobe could not read the video: {(p.stderr or "No metadata returned").strip()}')
    try:
        d = json.loads(p.stdout)
        streams = d.get('streams', [])
        if not any(s.get('codec_type') == 'video' for s in streams):
            raise ValueError('Select a video file.')
        duration = float(d['format']['duration'])
        if not __import__('math').isfinite(duration) or duration <= 0:
            raise ValueError('Invalid video duration.')
        return duration, any(s.get('codec_type') == 'audio' for s in streams)
    except (KeyError, TypeError, json.JSONDecodeError) as exc:
        raise ValueError('FFprobe returned invalid or incomplete video metadata.') from exc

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
