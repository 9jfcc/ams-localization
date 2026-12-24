"""Optional offline speaker hints. No transcript, addressee or translation inference."""
import time
start=time.perf_counter()
import os,sys,json,hashlib,subprocess,tempfile,argparse,re,math
from collections import Counter,defaultdict
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor
os.environ.update(HF_HUB_OFFLINE='1',TRANSFORMERS_OFFLINE='1',HF_HUB_DISABLE_PROGRESS_BARS='1',PYANNOTE_METRICS_ENABLED='0',HF_HUB_DISABLE_TELEMETRY='1')
import backend as b
BIN=Path.home()/'.gemini/config/skills/torrentx/bin/alass-windows64/ffmpeg/bin'
SECOND=Path(b.MODELS)/'common-voice-gender-detection'
DASH=re.compile(r'^\s*[-–—]\s*\S.*?\s+[-–—]\s*\S')
SELF=re.compile(r"\b(?:i|me|myself|we|us|ourselves|ready|guilty|innocent|sorry|afraid|scared|tired|alone|married|sure|lost|fine|hurt|happy|excited|terrified|glad|late|awake|alive|sick|busy|free|starving|hungry|lucky|proud|cold|exhausted|drunk|done|okay|kidding|good|safe|back|here)\b",re.I)
def digest(data):return hashlib.sha256(data).hexdigest()
def fingerprint(path):
    size=path.stat().st_size
    with path.open('rb') as f:
        a=f.read(262144); f.seek(max(0,size-262144));a+=f.read(262144)
    return [str(path.resolve()),size,path.stat().st_mtime_ns,digest(a)]
def stream(video,track):
    args=[str(BIN/'ffprobe.exe'),'-v','error','-select_streams','a','-show_entries','stream=index,channel_layout:stream_tags=language','-of','json',str(video)]
    streams=json.loads(subprocess.check_output(args,timeout=15))['streams']
    if track is None:
        english=[i for i,r in enumerate(streams) if r.get('tags',{}).get('language','').lower() in ('eng','en')]
        if not english and (len(streams)!=1 or streams[0].get('tags',{}).get('language','und') not in ('','und')):raise ValueError('No English stream. Specify --track N explicitly.')
        track=english[0] if english else 0
    if not 0<=track<len(streams):raise ValueError('Invalid track')
    return track,streams[track].get('channel_layout','')
def decode(video,track,wav):
    t=time.perf_counter();ix,layout=stream(video,track)
    center=layout.startswith(('5.1','7.1','3.0'))
    args=['-af','pan=mono|c0=FC'] if center else ['-ac','1']
    subprocess.run([str(BIN/'ffmpeg.exe'),'-nostdin','-v','error','-i',str(video),'-map',f'0:a:{ix}',*args,'-ar','16000','-c:a','pcm_s16le',str(wav)],check=True,timeout=60)
    return b.Audio(str(wav)),ix,center,round(time.perf_counter()-t,3)
def vote(p,q):
    if any(not math.isfinite(x) for x in p+q):return '?','invalid'
    if p[2]>=.15:return '?','child_or_uncertain'
    if (p[0]>p[1])!=(q[0]>q[1]):return '?','disagree'
    if max(p)<.90 or max(q)<.85:return '?','low'
    return ('F' if p[0]>p[1] else 'M'),'agree'
def turnparts(a,e,segments,multi):
    spans=[]
    for x,y,label in sorted(segments):
        x,y=max(a,x),min(e,y)
        if y-x<.08:continue
        if spans and spans[-1][2]==label and x<=spans[-1][1]+.18:
            spans[-1]=(spans[-1][0],max(y,spans[-1][1]),label)
        else:spans.append((x,y,label))
    if not multi:
        if len({r[2] for r in spans})!=1 or sum(y-x for x,y,_ in spans)<.5*(e-a):return []
        return [(spans[0][0],spans[-1][1],spans[0][2])]
    if len(spans)!=2 or spans[0][2]==spans[1][2] or spans[0][1]>spans[1][0]+.04:return []
    return spans
def consensus(items):
    votes=defaultdict(Counter)
    for x in items:
        if x['speaker'] and x['hint']!='?':votes[x['speaker']][x['hint']]+=1
    for x in items:
        v=votes.get(x['speaker'])
        if not v or x['hint']=='?':continue
        if len(v)>1:
            leader,n=v.most_common(1)[0]
            if n<3 or n/sum(v.values())<.85 or leader!=x['hint']:
                x.update(hint='?',reason='speaker_conflict')
    return {k:dict(v) for k,v in votes.items()}
def second(model,clips):
    import torch,numpy as np
    ans=[None]*len(clips)
    # Similar-length batches reduce convolution padding.
    order=sorted(range(len(clips)),key=lambda i:len(clips[i]))
    with torch.inference_mode():
        for offset in range(0,len(order),16):
            idx=order[offset:offset+16]
            width=len(clips[idx[-1]])
            data=np.zeros((len(idx),width),np.float32)
            mask=np.zeros_like(data,dtype=np.int64)
            for j,i in enumerate(idx):
                x=clips[i]
                data[j,:len(x)]=(x-x.mean())/np.sqrt(x.var()+1e-7)
                mask[j,:len(x)]=1
            out=model(torch.from_numpy(data).to('cuda',torch.float16),attention_mask=torch.from_numpy(mask).to('cuda'))
            for i,p in zip(idx,out.logits.float().softmax(-1).cpu().tolist()):ans[i]=p
    return ans
def analyze(video,src,mode,track):
    cues=b.parse_srt(str(src))
    if not cues or len(set(c['id'] for c in cues))!=len(cues):raise ValueError('invalid SRT')
    b.assign_scenes(cues,3.5)
    choices=[c for c in cues if (SELF.search(c['text']) or DASH.search(c['text'])) and c['end']-c['start']>=.55]
    times={}
    if not choices:raise ValueError('No eligible dialogue')
    missing=[]
    if not Path(b.W2V_DIR).is_dir():missing.append('wav2vec2-age-gender')
    if not SECOND.is_dir():missing.append('common-voice-gender-detection')
    if mode=='turns' and not Path(b.DIAR_CONFIG).is_file():missing.append('pyannote-speaker-diarization-3.1/config_local.yaml')
    if missing:
        raise FileNotFoundError(
            f"Voice models missing in {b.MODELS}: {', '.join(missing)}. "
            "Download the 3 local models (~3.75 GB total) and set AMS_MODELS_DIR to their folder, "
            "or run Lite mode without --voice. See README.md for details."
        )
    with tempfile.TemporaryDirectory() as tmp,ThreadPoolExecutor(1) as pool:
        dec=pool.submit(decode,video,track,Path(tmp)/'clip.wav')
        import torch
        if not torch.cuda.is_available():raise RuntimeError('GPU required, slow CPU fallback disabled')
        from transformers import Wav2Vec2ForSequenceClassification
        primary=b.GenderModel('cuda',True)
        verifier=Wav2Vec2ForSequenceClassification.from_pretrained(str(SECOND),local_files_only=True,use_safetensors=True).eval().half().to('cuda')
        if [verifier.config.id2label[j].lower() for j in [0,1]]!=['female','male']:raise RuntimeError('unexpected label mapping')
        times['load']=time.perf_counter()-start
        audio,ix,center,times['decode_parallel']=dec.result()
    if cues[-1]['start']>audio.dur+3:raise ValueError('video and SRT durations disagree')
    import numpy as np
    times['ready']=time.perf_counter()-start
    print('ready',len(choices),round(times['ready'],2),flush=True)
    jobs=[];clips=[];counts=Counter();segments=[];mapping={}
    if mode=='turns':
        pieces=[];n=0
        for c in choices:
            a=max(0,c['start']-.14);chunk=audio.get(a,min(c['end']+.14,a+8))
            mapping[c['id']]=n/b.SR-a
            pieces.extend((chunk,np.zeros(4000,np.float32)));n+=len(chunk)+4000
        segments=b.diarize_array(np.concatenate(pieces),'cuda',32)
        if not segments:raise RuntimeError('empty speaker timeline')
    times['diarization']=time.perf_counter()-start-times['ready']
    for c in choices:
        multi=bool(DASH.search(c['text']))
        if mode=='turns':
            shift=mapping[c['id']]
            a=c['start']+shift;e=c['end']+shift
            if e-a>7.7:counts['long']+=1;continue
            spans=[(x-shift,y-shift,s) for x,y,s in turnparts(a,e,segments,multi)]
        else:spans=[] if multi else [(c['start'],c['end'],None)]
        if not spans:counts['ambiguous_turn']+=1;continue
        for j,(x,y,s) in enumerate(spans):
            mid=(x+y)/2
            clip=audio.get(max(x,mid-1.55),min(y,mid+1.55))
            if len(clip)<.55*b.SR or clip.std()<.002:counts['short_or_quiet']+=1;continue
            jobs.append(dict(i=c['id'],part=j+1 if multi else 0,scene=c['scene'],speaker=s,start=round(x,3),end=round(y,3)))
            clips.append(clip)
    if not jobs:raise RuntimeError('no clear voice clips')
    tick=time.perf_counter()
    first=primary.predict(clips)[0].tolist();times['primary']=time.perf_counter()-tick
    tick=time.perf_counter()
    other=second(verifier,clips);times['second']=time.perf_counter()-tick
    for j,p,q in zip(jobs,first,other):
        hint,reason=vote(p,q)
        j.update(hint=hint,reason=reason,primary=[round(k,4) for k in p],second=[round(k,4) for k in q])
    memory=consensus(jobs)
    hints={}
    for j in jobs:
        counts[j['reason']]+=1
        if j['hint']=='?':continue
        code=str(j['i'])
        if j['part']:
            chars=list(hints.get(code,'??'));chars[j['part']-1]=j['hint'];hints[code]=''.join(chars)
        else:hints[code]=j['hint']
    return dict(mode=mode,track=ix,center=center,gpu=torch.cuda.get_device_name(),cues=len(cues),selected=len(choices),jobs=len(jobs),hint_count=len(hints),two_part=sum(len(v)==2 for v in hints.values()),counts=dict(counts),seconds={k:round(v,3) for k,v in times.items()},hints=hints,speaker_votes=memory,detail=jobs)
def main():
    p=argparse.ArgumentParser()
    p.add_argument('video',type=Path);p.add_argument('source',type=Path);p.add_argument('out',type=Path)
    p.add_argument('--mode',choices=['fast','turns'],default='fast')
    p.add_argument('--track',type=int);p.add_argument('--fresh',action='store_true')
    a=p.parse_args()
    key=digest(json.dumps([fingerprint(a.video),digest(a.source.read_bytes()),a.mode,a.track,
        *[fingerprint(path) for path in (Path(__file__),Path(b.__file__),Path(b.W2V_DIR)/'model.safetensors',SECOND/'model.safetensors',Path(b.DIAR_CONFIG))]]).encode())
    a.out.mkdir(exist_ok=True,parents=True)
    dest=a.out/(a.mode+'-'+key[:16]+'.json')
    cached=dest.exists() and not a.fresh
    if cached:
        report=json.loads(dest.read_text('utf8'))
        if report['key']!=key:raise ValueError('invalid cache')
    else:
        report=analyze(a.video,a.source,a.mode,a.track)
        report['key']=key;report['srt_sha256']=digest(a.source.read_bytes())
        report['seconds']['total']=round(time.perf_counter()-start,3)
        with tempfile.NamedTemporaryFile('w',encoding='utf8',dir=a.out,delete=False) as f:
            json.dump(report,f,ensure_ascii=False)
        os.replace(f.name,dest)
    print(json.dumps(dict(path=str(dest),cached=cached,wall_s=round(time.perf_counter()-start,3),**{k:v for k,v in report.items() if k not in ('detail','hints','speaker_votes','key','srt_sha256')})))
if __name__=='__main__':main()
