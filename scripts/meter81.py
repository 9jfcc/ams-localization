"""Foreground or concurrent bounded Gemini group quota snapshots. No media or dialogue sent."""
import sys,os,time,json,subprocess,tempfile
from pathlib import Path
AGY=Path.home()/'AppData/Local/agy/bin/agy.exe'
def snapshot(doc):
    if doc.get('status')!='SUCCESS' or doc.get('command',{}).get('name')!='usage':raise ValueError()
    out={}
    for group in doc['command']['data']['groups']:
        for b in group['buckets']:
            if b['id'] not in ('gemini-weekly','gemini-5h'):continue
            pct=b['remaining_fraction']
            if type(pct) not in (int,float) or not 0<=pct<=1:raise ValueError()
            out[b['id'][7:]]=[pct,b.get('reset_time')]
    if set(out)!={'5h','weekly'}:raise ValueError()
    return dict(at=time.time(),remaining=out)
def diff(a,b):
    if 'error' in a or 'error' in b or a['at']>=b['at']:return {'status':'unavailable'}
    out={'group':'Gemini','start':a['at'],'end':b['at']}
    for k in ('weekly','5h'):
        x,t=a['remaining'][k];y,u=b['remaining'][k]
        reason='reset' if u!=t else 'increase' if y>x else 'ok' if t else 'unknown_reset'
        out[k]=dict(before=round(x*100,4),after=round(y*100,4),points=round((x-y)*100,4) if reason=='ok' else None,status=reason)
    return out
def save(p,data):
    with tempfile.NamedTemporaryFile('w',dir=p.parent,delete=False,encoding='utf8') as f:
        json.dump(data,f,separators=(',',':'))
    os.replace(f.name,p)

from datetime import datetime
KEYS=('input_tokens','output_tokens','cache_read_tokens')
def sample():
    try:
        res=subprocess.run([str(AGY),'usage','--json'],capture_output=True,timeout=18,check=True,creationflags=getattr(subprocess,'CREATE_NO_WINDOW',0))
        return snapshot(json.loads(res.stdout))
    except Exception as e:
        return dict(error=type(e).__name__,at=time.time())

def logpath(w):
    for p in w.resolve().parents:
        if p.name=='scratch' and p.parent.parent.name=='brain':
            return p.parent/'.system_generated/logs/transcript_full.jsonl'
    return None
def tokens(w):
    # Include user follow-ups before publication. Stop before the next task.
    # Count model counters only, never export prompts, responses or tool arguments.
    path=logpath(w)
    if not path or not path.is_file():return {'status':'no_log'}
    wall=json.loads((w/'run.json').read_bytes())['wall']/1e9
    pub=w/'published.json'
    end=json.loads(pub.read_bytes())['at'] if pub.exists() else wall
    zeros=[];previous=None
    followups=0
    start=None;stop=False;final=False;counts=[0,0,0];n=0;models=set();seen=set();missing=0
    with path.open(encoding='utf-8-sig') as f:
        for line in f:
            try:
                r=json.loads(line);stamp=datetime.fromisoformat(r['created_at'].replace('Z','+00:00')).timestamp() if r.get('type')=='USER_INPUT' else 0
            except (ValueError,KeyError,TypeError):continue
            if r.get('type')=='USER_INPUT':
                if stamp<=wall:
                    start=stamp;counts=[0,0,0];n=missing=0;models.clear();seen.clear();final=False;zeros.clear();previous=None
                elif start is not None:
                    if stamp>end:stop=True;break
                    followups+=1;final=False
                continue
            if start is None or r.get('type')!='PLANNER_RESPONSE':continue
            step=r.get('step_index')
            if type(step)!=int:missing+=1;continue
            if step in seen:continue
            seen.add(step)
            if not all(isinstance(r.get(k),int) and r[k]>=0 for k in KEYS):
                missing+=1;continue
            if previous is not None and r['cache_read_tokens']==0:
                zeros.append(dict(step=step,input_tokens=r['input_tokens'],previous_cache=previous))
            previous=r['cache_read_tokens']
            for j,k in enumerate(KEYS):counts[j]+=r[k]
            n+=1;models.add(str(r.get('model','unknown')))
            final=not r.get('tool_calls') and bool(r.get('content'))
    if not n:return {'status':'no_counters'}
    return dict(status='partial' if missing else 'complete' if final or stop else 'through_last_step',
        cache_zero_steps=zeros,cache_zero_count=len(zeros),scope='task_start_turn_through_publication_turn',followups=followups,published_at=end if pub.exists() else None,last_step=max(seen),responses=n,models=sorted(models),**dict(zip(KEYS,counts)),input_plus_output=sum(counts[:2]))
def collect(w):
    try:result=tokens(w)
    except (OSError,KeyError,TypeError,ValueError):result={'status':'no_log'}
    save(w/'tokens.json',result)
    return result
def monitor(w,watch):
    save(w/'meter.json',dict(status='starting',watch=watch))
    a=sample()
    save(w/'quota-start.json',a)
    save(w/'meter.json',dict(status='waiting',watch=watch,start_error=a.get('error')))
    if not watch:return
    limit=time.monotonic()+1800
    while not (w/'published.json').exists():
        if time.monotonic()>limit:
            save(w/'meter.json',dict(status='timeout'));return
        time.sleep(.25)
    complete(w,a,True)
def summarize(w,usage):
    """Join completed counters with timing in the watcher, never query a second time."""
    def get(name):
        try:return json.loads((w/name).read_bytes())
        except (ValueError,OSError):return {}
    r=get('report.json')
    runs=[]
    if (w/'attempts.ndjson').exists():
        for raw in (w/'attempts.ndjson').read_bytes().splitlines():
            try:runs.append(json.loads(raw))
            except ValueError:continue
    data={k:r[k] for k in ('ass_s','ass_output','lang','scenes','es','total_s','prepare_s','translation_interval_s','check_build_s','timer_valid','audio_wall_s','cache_hit','active_hints','dialogue','omitted','applied','formatted','trimmed','over19','over40','advisories','accepted','flags','batches') if k in r}
    data.update(version=81,mode='Voice' if (w/'voice.json').exists() else 'Lite',finish_attempts=len(runs),checks_ms=round(sum(x.get('check_ms',0) for x in runs),2),scope=usage.get('scope','shared account'),tokens=usage.get('tokens',{}))
    for key in ('weekly','5h'):
        data[key]=usage.get(key,{'status':usage.get('status','unavailable'),'points':None})
    if runs:
        data['first_flags']=len(runs[0].get('flags',{}))
        data['last_attempt']=runs[-1]['status']
        data['retry_interval_s']=round(runs[-1]['at']-runs[0]['at'],3)
    if r.get('timer_valid') and 'audio_wall_s' in r:data['without_audio_s']=round(r['total_s']-r['audio_wall_s'],4)
    save(w/'summary.json',data)


def complete(w,a,watch):
    b=sample()
    report=diff(a,b)
    if 'error' in a or 'error' in b:report.update(before_error=a.get('error'),after_error=b.get('error'))
    if a.get('at',0)>json.loads((w/'published.json').read_bytes())['at']:
        report={'status':'start_too_late'}
    report.update(scope='Gemini shared balance between samples',tokens=collect(w))
    if 'at' in b:report['end_sample']=b
    report['tokens']['coverage']='at_meter_exit'
    save(w/'usage.json',report)
    if watch:
        until=time.monotonic()+55
        while report['tokens']['status'] not in ('complete','no_log') and time.monotonic()<until:
            time.sleep(1.5)
            current=collect(w)
            current['coverage']='at_meter_exit'
            if report['tokens']!=current:
                report['tokens']=current;save(w/'usage.json',report)
    try:summarize(w,report)
    except (OSError,ValueError,TypeError,KeyError):pass
    save(w/'meter.json',dict(status='finished',tokens=report['tokens']['status'],quota=report.get('status','see_windows')))
def signal(w):
    save(w/'published.json',dict(at=time.time()))
    try:state=json.loads((w/'meter.json').read_bytes())
    except (OSError,ValueError):state={}
    if state.get('watch') and state.get('status') in ('starting','waiting'):
        return 'usage.json pending'
    try:a=json.loads((w/'quota-start.json').read_bytes())
    except (OSError,ValueError):a={'error':'missing baseline'}
    complete(w,a,False)
    return 'usage.json'
if __name__=='__main__':
    w=Path(sys.argv[1])
    t=collect(w)
    t['coverage']='at_refresh'
    save(w/'tokens.json',t)
    if (w/'usage.json').exists():
        report=json.loads((w/'usage.json').read_bytes());report['tokens']=t;save(w/'usage.json',report);summarize(w,report)
    print(json.dumps(t))

