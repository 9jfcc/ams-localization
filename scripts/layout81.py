"""Build the optional viewing copy from a completed Arabic SRT with unchanged timestamps."""
from pathlib import Path
import sys,json,re
head="""[Script Info]
Title: AMS V81
ScriptType: v4.00+
PlayResX: 1480
PlayResY: 1080
ScaledBorderAndShadow: yes
WrapStyle: 2
YCbCr Matrix: TV.709

[V4+ Styles]
Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding
Style: Dialogue,Tahoma,54,&H00FFFFFF,&H00FFFFFF,&H0014110D,&H80000000,0,0,0,0,100,100,0,0,1,3,1,2,35,35,48,1
Style: Upper,Tahoma,51,&H00F0FFFF,&H00FFFFFF,&H0014110D,&H80000000,0,0,0,0,100,100,0,0,1,3,1,8,35,35,42,1
Style: Map,Tahoma,37,&H00DDF3FF,&H00FFFFFF,&H00151109,&H80000000,-1,0,0,0,100,100,0,0,1,2,1,5,8,8,8,1

[Events]
Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text
"""
def render(data,layout):
 meta=json.loads(layout.read_text('utf8'))
 timeline=meta['timeline']
 blocks=re.split(r'\n\s*\n',data.decode('utf-8-sig').strip())
 if len(blocks)!=len(timeline):raise ValueError('Different cue count')
 events=[]
 for i,(block,(ts,start,end,upper)) in enumerate(zip(blocks,timeline),1):
  number,times,text=block.split('\n',2)
  if number!=str(i) or ts!=times or not re.search('[ء-ي]',text):raise ValueError(f'Check cue {i}')
  if re.search(r'[{}\\]',text):raise ValueError(f'Unexpected ASS controls at {i}')
  text=text.replace('\n',r'\N').replace('<i>',r'{\i1}').replace('</i>',r'{\i0}')
  style='Upper' if upper else 'Dialogue'
  events.append(f'Dialogue: 1,{start},{end},{style},,0,0,0,,{text}\n')
 for start,end,x,y,label in meta['signs']:
  events.append(f'Dialogue: 0,{start},{end},Map,,0,0,0,,{{\\pos({x},{y})}}{label}\n')
 return (head+''.join(events)).replace('\n','\r\n').encode('utf-8-sig')
