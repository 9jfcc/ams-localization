"""Route language selection without invalidating existing English audio cache keys."""
import json,sys,subprocess,re
import voice as v
from functools import partial
from types import SimpleNamespace

# Scope the window flags to this worker's media commands, never to global subprocess.
# Keep voice.py unmodified because its file fingerprint identifies existing caches.
def media_commands():
    flags=getattr(subprocess,'CREATE_NO_WINDOW',0)
    return SimpleNamespace(run=partial(subprocess.run,creationflags=flags),
                           check_output=partial(subprocess.check_output,creationflags=flags))

def select(streams,lang):
    if len(streams)==1:return 0
    codes={'en':('en','eng'),'tr':('tr','tur'),'ja':('ja','jpn'),'pt':('pt','por'),'es':('es','spa')}.get(lang,(lang,))
    choices=[i for i,r in enumerate(streams) if r.get('tags',{}).get('language','').lower() in codes]
    if not choices or (lang=='tr' and len(choices)>1):raise ValueError('Ambiguous or missing audio track. Set --track N')
    return choices[0]
def stream(video,track):
    data=json.loads(media_commands().check_output([str(v.BIN/'ffprobe.exe'),'-v','error','-select_streams','a','-show_entries','stream=index,channel_layout:stream_tags=language','-of','json',str(video)],timeout=15))['streams']
    if track is None:track=select(data,lang)
    if not 0<=track<len(data):raise ValueError('Invalid audio track')
    return track,data[track].get('channel_layout','')
TRSELF=re.compile(r"\b(?:ben|bana|benim|bende|biz|beni|benimle|bizim|bizimle|benimki|üzgünüm|pardon|tamam|özür|eminim|hazırım|\w{2,}(?:[ıiuü]m|[ıiuü]z|d[ıiuü]m|yorum|yoruz|eceğim|acağım))\b",re.I)
if __name__=='__main__':
    lang=sys.argv.pop(1)
    # Preserve the original cache namespace for unchanged engine files.
    # Only the key uses these logical names. All bytes come from this bundle.
    fingerprint=v.fingerprint
    def cache_identity(path):
        fields=fingerprint(path)
        if path in (v.Path(v.__file__),v.Path(v.b.__file__)):
            fields[0]=str(v.Path.home()/'.gemini/config/skills/ams-speaker-hints'/path.name)
        return fields
    v.fingerprint=cache_identity
    v.subprocess=media_commands()
    v.stream=stream
    if lang=='tr':v.SELF=TRSELF
    elif lang not in ('en','tr'):v.SELF=re.compile(r'[^\W\d_]',re.UNICODE)
    v.main()

