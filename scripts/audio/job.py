"""Opt-in job runner. Never changes the AMS Lite installation."""
import time
START=time.perf_counter_ns();WALL=time.time_ns()
import json,argparse,subprocess,sys,os
from pathlib import Path
HERE=Path(__file__).resolve().parent
LITE=HERE.parent/'ams81.py'
GPU=Path('C:/rocm312/Scripts/python.exe')
CACHE=Path.home()/'.gemini/ams-voice-cache'
def run():
    p=argparse.ArgumentParser()
    sub=p.add_subparsers(dest='op',required=True)
    r=sub.add_parser('prepare');r.add_argument('--watch',action='store_true')
    r.add_argument('video',type=Path);r.add_argument('src',type=Path);r.add_argument('job',type=Path)
    r.add_argument('--mode',choices=['turns','fast'],default='fast')
    r.add_argument('--track',type=int);r.add_argument('--fresh',action='store_true')
    f=sub.add_parser('finish');f.add_argument('--patch',type=Path);f.add_argument('job',type=Path);f.add_argument('--out',type=Path)
    f.add_argument('--non-dialogue',nargs='+',default=[])
    f.add_argument('--clear-patch',action='store_true')
    f.add_argument('--layout',type=Path)
    f.add_argument('--both',action='store_true')
    f.add_argument('--keep',nargs='+',default=[])
    sys.path.insert(0,str(LITE.parent))
    import ams81 as a
    a.ext.options(r)
    sub.add_parser('ready').add_argument('job',type=Path)
    sub.add_parser('status').add_argument('job',type=Path)
    args=p.parse_args()
    a.START=START;a.WALL=WALL
    w=args.job.resolve()
    if args.op=='ready':return a.ready(w)
    if args.op=='status':return a.status(w)
    if args.op=='finish':
        au=a.load(w/'voice.json')
        output=a.finish(w,args.out,args.non_dialogue,args.keep,args.patch,args.clear_patch,args.layout,args.both)
        output.update(au)
        output['prepare_without_voice_s']=round(output['prepare_s']-au['audio_wall_s'],4)
        a.save(w/'report.json',output)
        a.meter(w,'after',output)
        return output
    import context81
    w=context81.setup(args,w)
    try:return prepare_voice(w,args,a)
    except (OSError,ValueError,RuntimeError,KeyError,subprocess.TimeoutExpired) as e:
        if args.watch:
            w.mkdir(parents=True,exist_ok=True)
            a.announce(w,{'failed':str(e)})
        raise
def prepare_voice(w,args,a):
    src=args.src.resolve(strict=True)
    vid=args.video.resolve(strict=True)
    lang=a.ext.lang(Path(args.media['origin']) if args.media else src,a.parse(src.read_bytes()),args.src_lang)
    cmd=[str(GPU),'-B',str(HERE/'audio81.py'),lang,str(vid),str(src),str(CACHE if lang=='en' else CACHE/(lang+'81')),'--mode',args.mode]
    if args.fresh:cmd.append('--fresh')
    if args.track is not None:cmd.extend(['--track',str(args.track)])
    tic=time.perf_counter()
    task=subprocess.run(cmd,creationflags=getattr(subprocess,'CREATE_NO_WINDOW',0),stdin=subprocess.DEVNULL,stdout=subprocess.PIPE,encoding='utf8',errors='replace',timeout=85,env=dict(os.environ,PYTHONUTF8='1',PYTHONDONTWRITEBYTECODE='1'))
    if task.returncode:raise RuntimeError('Audio analysis failed. No translation started.')
    elapsed=round(time.perf_counter()-tic,4)
    outcome=json.loads(task.stdout.strip().splitlines()[-1])
    rep=a.load(Path(outcome['path']))
    hints=rep['hints']
    if not hints or len(hints)!=rep['hint_count'] or a.sha(src.read_bytes())!=rep['srt_sha256']:
        raise RuntimeError('No usable audio or mismatched SRT')
    result=a.prepare(src,w,hints,clean=True,lang=lang,es=args.es,glossary=args.glossary,series=args.series,rtl=not args.no_rtl,short=True,layout_file=getattr(args,"layout",None),media=args.media,who=getattr(args,"who",None))
    used=len(hints)
    if rep['cues']!=result['cues']:raise RuntimeError('SRT count mismatch')
    au=dict(mode=args.mode,cache_hit=outcome['cached'],audio_wall_s=elapsed,hints=used,track=rep['track'],two_part=rep['two_part'],gpu=rep['gpu'],audio_report=outcome['path'])
    a.save(w/'voice.json',au)
    state=a.load(w/'run.json')
    if state['sha']!=rep['srt_sha256']:raise RuntimeError('SRT changed during analysis')
    state.update(ready=time.perf_counter_ns())
    a.save(w/'run.json',state)
    result.update(au)
    a.meter(w,"before",result,args.watch)
    if args.watch and os.getenv('AMS_NO_QUOTA')!='1' and 'meter_error' not in result:sys.exit(0)
    return result
if __name__=='__main__':
    sys.stdout.reconfigure(encoding='utf8')
    try:
        result=run()
        import ams81
        print(ams81.display(result))
    except subprocess.TimeoutExpired:sys.exit('Audio reached the 85 second limit. Stopped before translation.')
    except (OSError,ValueError,RuntimeError,KeyError) as e:sys.exit(str(e))
