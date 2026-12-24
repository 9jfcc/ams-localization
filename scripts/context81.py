"""Bind work to the supplied conversation. Do not infer identity from file activity."""
import os,re,tempfile
from pathlib import Path

def workspace(value,watch,brain=None):
    root=(brain or Path.home()/'.gemini/antigravity/brain').resolve()
    raw=str(value)
    if re.fullmatch(r'[0-9a-fA-F]{8}-(?:[0-9a-fA-F]{4}-){3}[0-9a-fA-F]{12}',raw):
        value=root/raw/'scratch'
    w=Path(value).resolve()
    def conversation(path):
        for parent in (path,*path.parents):
            if parent.name.lower()=='scratch' and parent.parent.parent==root:
                return parent
    scratch=conversation(w)
    if not scratch and watch:
        scratch=conversation(Path.cwd().resolve())
        if scratch:w=scratch
    if not scratch:
        if watch and os.getenv('AMS_NO_QUOTA')!='1':
            raise ValueError('Use current conversation UUID or its full brain/<id>/scratch path instead of an external folder.')
        if w.is_dir() and any(w.iterdir()):return Path(tempfile.mkdtemp(prefix='ams81-',dir=w))
        return w
    log=scratch.parent/'.system_generated/logs/transcript_full.jsonl'
    if watch and not log.is_file():
        raise ValueError('No transcript for supplied chat. Check current conversation ID.')
    scratch.mkdir(exist_ok=True)
    if w==scratch or w.exists():
        w=Path(tempfile.mkdtemp(prefix='ams81-',dir=scratch))
    else:
        w.mkdir(parents=True,exist_ok=False)
    return w

def assets(src,glossary,bundle,layout):
    # Named companions are scoped to the exact input. Generic names require opt-in.
    src=src.resolve()
    stem=src.with_suffix('')
    if stem.suffix.lower() in ('.en','.eng','.tr','.tur'):stem=stem.with_suffix('')
    def find(kind,extra):
        specific=stem.with_name(stem.name+'.'+kind+'.json')
        if specific.is_file():return specific
        if bundle:
            for name in extra:
                p=src.parent/name
                if p.is_file():return p
    g=glossary or find('glossary',('glossary.json','ranks.json'))
    side=layout or find('layout',('layout.json',))
    return (g.resolve(strict=True) if g else None,side.resolve(strict=True) if side else None)

def setup(args,w):
    args.glossary,args.layout=assets(args.src,args.glossary,args.bundle,args.layout)
    job=workspace(w,args.watch)
    if job!=w.resolve():
        print('W='+str(job),flush=True)
    args.media=None
    if args.src.suffix.lower()!='.srt' or args.sub_index is not None:
        import media81
        try:args.media=media81.setup(args,job)
        except (OSError,ValueError,KeyError) as exc:
            if args.watch:
                from meter81 import save
                job.mkdir(exist_ok=True,parents=True)
                save(job/'prepared.json',{'failed':str(exc)})
            raise
    return job

