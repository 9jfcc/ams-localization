"""Offline checks of the whole command. Run: python selftest81.py"""
import json,os,re,subprocess,sys,tempfile
from pathlib import Path
HERE=Path(__file__).resolve().parent
C=lambda t:re.sub(r'[\u200e\u200f\u202a-\u202e]','',t)
def srt(rows):return ''.join(f'{i}\n00:00:{i*3:02},000 --> 00:00:{i*3+2:02},500\n{s}\n\n' for i,s in enumerate(rows,1))
def main():
    with tempfile.TemporaryDirectory() as tmp:
        d=Path(tmp);env=dict(os.environ,AMS_NO_QUOTA='1',AMS_SERIES_HOME=str(d/'db'),PYTHONIOENCODING='utf-8',PYTHONDONTWRITEBYTECODE='1')
        def run(*a,ok=True):
            r=subprocess.run([sys.executable,str(HERE/'ams81.py'),*map(str,a)],env=env,capture_output=True,text=True,encoding='utf8')
            assert (r.returncode==0)==ok,(a,r.stdout[-400:],r.stderr[-600:]);return r.stdout+r.stderr
        def job(name,text,answer,*opts,out='.ar.srt',fin=()):
            src=d/name;src.write_text(text,'utf8');w=d/('w-'+name);run('prepare',src,w,*opts)
            packet=(w/'input.txt').read_text('utf8').splitlines()
            ids=[int(x.split('/')[0]) for x in packet]
            (w/'batch_001.txt').write_text(''.join(f'{i}|{answer[i]}\n' for i in ids),'utf8')
            assert not json.loads(run('status',w)).get('missing')
            o=d/(name+out);log=run('finish',w,'--out',o,*fin);return packet,o.read_text('utf-8-sig'),log,w
        # Position tag is kept without reaching the translator. Lines without words are valid. Stops follow the file.
        p,o,_,_=job('a.en.srt',srt(['{\\an8}The train is leaving.','We should go home now.','117!','It was raining all day.']),{1:'القطار يغادر.',2:'علينا العودة إلى المنزل الآن.',3:'117!',4:'كان المطر يهطل طوال اليوم.'},'--src-lang','en')
        assert 'an8' not in p[0] and '{\\an8}\u202bالقطار يغادر.\u202c' in o and '\u202b117!\u202c' in o,o
        # Japanese names become labels, glossary works without spaces and may keep a Latin word.
        (d/'g.json').write_text(json.dumps({'伊角':{'ar':'إيسومي','gender':'M'},'ヒカル':'هيكارو','SAI':'sai'},ensure_ascii=False),'utf8')
        ja=srt(['（伊角）ヒカルは強いね','（ヒカル）ありがとう','（伊角）もう帰るよ','（ため息）SAI','（ヒカル）待って'])
        ans={1:'هيكارو قوي',2:'شكراً',3:'سأعود الآن',4:'sai',5:'انتظر'}
        p,o,_,w=job('b.ja.srt',ja,ans,'--src-lang','ja','--glossary',d/'g.json')
        assert '伊角|ヒカルは' in p[0] and 'ヒカル|ありがとう' in p[1] and 'ため息' in p[3] and 'sai' in o,p
        assert {t[0] for t in json.loads((w/'run.json').read_text('utf8'))['terms']}=={'伊角','ヒカル','SAI'}
        # Speaker names borrowed from a second track.
        p,_,_,_=job('c.en.srt',srt(['Hikaru is strong.','Thank you.','I am going home.','Sai is here.','Please wait.']),{1:'هيكارو قوي',2:'شكراً',3:'سأعود الآن',4:'ساي هنا',5:'انتظر'},'--src-lang','en','--who',d/'b.ja.srt')
        assert '伊角|Hikaru' in p[0] and 'ヒカル|Thank' in p[1] and p[3].split('|')[0].count(' ')==0,p
        # ASS: cast names, top style, RTL, inline styling, karaoke and no empty or broken lines.
        head='[Script Info]\nScriptType: v4.00+\n\n[V4+ Styles]\nFormat: Name, Fontname, Fontsize, Alignment\nStyle: Main,Arial,40,2\nStyle: Up,Arial,40,8\nStyle: Sign,Arial,40,2\n\n[Events]\nFormat: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text\n'
        ev=[('Main','Akira',r'Yes,\NI know\Nthat'),('Up','Mika','Come back!'),('Sign','',r'{\pos(9,9)}The\NBig\NHouse'),('Main','Akira',r'I am {\i1}really{\i0} fine'),('Song','',r'{\k20}la {\k30}la'),('Main','Mika','Good night.')]
        ass=head+''.join(f'Dialogue: 0,0:00:{i*3:02}.00,0:00:{i*3+2:02}.50,{s},{n},0,0,0,,{t}\n' for i,(s,n,t) in enumerate(ev,1))
        p,o,_,w=job('d.en.ass',ass,{1:'نعم',2:'ارجعي!',3:'البيت الكبير',4:'أنا بخير حقاً',5:'لا لا',6:'تصبح على خير'},'--src-lang','en',out='.ar.ass',fin=['--both'])
        assert ' Akira|' in p[0] and ' Mika|' in p[1] and 'sign|' in p[2],p
        t=[x.split(',',9)[9] for x in o.splitlines() if x.startswith('Dialogue')]
        assert C(t[0])=='نعم' and C(t[2])==r'{\pos(9,9)}البيت\Nالكبير' and all('\u202b' in x for x in t),t
        assert re.sub('[^{}\\\\a-z0-9]','',t[4])==r'{\k20}{\k30}' and '{\\an8}\u202bارجعي!' in (d/'d.en.ass.ar.srt').read_text('utf-8-sig'),t
        # Series memory: a replayed scene is not sent again, approved wording wins, and style carries over.
        scene=['This is all your fault, you know.','I never wanted any of this.','Please, just leave me alone.']
        one=scene+['The first morning.'];two=['A new day begins.']+scene+['The second morning.']
        a1={1:'كل هذا بسببك',2:'لم أرد أياً من هذا',3:'أرجوك، دعني وشأني',4:'الصباح الأول'}
        p,_,_,_=job('Show.S01E01.en.srt',srt(one),a1,'--src-lang','en')
        good=srt(['كل هذا بسببكِ','لم أرد أياً من هذا','أرجوكِ، دعيني وشأني','الصباح الأول']);(d/'ok.srt').write_text(good,'utf8')
        assert json.loads(run('approve',d/'Show.S01E01.en.srt',d/'ok.srt'))['approved']==4
        p,o,log,w=job('Show.S01E02.en.srt',srt(two),{1:'يبدأ يوم جديد',5:'الصباح الثاني'},'--src-lang','en')
        assert len(p)==2 and 'دعيني وشأني' in o and '"reused":3' in log,(p,log)
        (w/'fix.ndjson').write_text('[3,"لم أطلب أياً من هذا"]\n','utf8');run('finish',w,'--out',d/'again.srt','--patch',w/'fix.ndjson')
        assert 'لم أطلب' in (d/'again.srt').read_text('utf-8-sig')
        p,_,_,_=job('Show.S01E03.en.srt',srt(two),{i:'نص' for i in range(1,6)}|{1:'يبدأ يوم جديد',5:'الصباح الثاني'},'--src-lang','en','--series','off');assert len(p)==5
    print('selftest ok')
if __name__=='__main__':main()
