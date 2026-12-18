from pathlib import Path
exec(Path('render_trip.py').read_text(encoding='utf-8-sig').split('proc=subprocess.Popen')[0])
import wave,textwrap
p=Path('results/lesson')
lines=[x.split('|') for x in (p/'script.txt').read_text(encoding='utf-8-sig').splitlines()]
out=Path('output/TrafficPulse-Technical-Walkthrough.mp4')
playlist=[];subs=[];clock=0
def stamp(t):
 n=round(t*1000)
 return f'{n//3600000:02}:{n//60000%60:02}:{n//1000%60:02},{n%1000:03}'
def fit(x,y,s,w,size,c):
 while font(size,True).getlength(s)>w:size-=1
 label(x,y,s,size,c)
def save(sec):
 f=f'card{len(playlist)}.png'
 im.save(p/f,compress_level=1)
 playlist.append(f"file '{f}'\nduration {sec}")
with wave.open(str(p/'lecture.wav'),'wb') as dst:
 for i,row in enumerate(lines):
  j,k=divmod(i,3)
  title,source=lines[j*3][:2]
  with wave.open(str(p/f'{i}.wav'),'rb') as w:
   if not i:dst.setparams(w.getparams())
   hz=w.getframerate()
   data=w.readframes(w.getnframes())
   sec=w.getnframes()/hz+.4
   dst.writeframes(data+bytes(round(hz*.4)*w.getsampwidth()*w.getnchannels()))
  subs.append(f'{i+1}\n{stamp(clock)} --> {stamp(clock+sec)}\n{row[-1]}\n\n')
  clock+=sec
  im=Image.new('RGB',(1280,720),bg);d=ImageDraw.Draw(im)
  label(52,39,'TRAFFICPULSE    /    ENGINEERING WALKTHROUGH',18,mint)
  label(1090,39,f'CHAPTER   {j+1:02} / 16',17,gray)
  fit(50,98,title,1170,44,white)
  label(52,155,source,23,gold)
  if j in (0,9):
   im.paste(base.crop((48,114,856,569)).resize((620,350)),(50,185))
   def pt(a):
    x,y=xy(a);return (50+(x-48)*620/808,185+(y-114)*350/455)
   for a,c,width in zip(routes,[gold,mint],[8,4]):
    d.line([pt(xy(v)) for v in a['points']],c,width)
   label(60,515,'© OpenStreetMap contributors   /   Simulated trip',16,white)
  else:
   box(50,194,620,332)
   label(76,227,'EXECUTION FLOW' if j!=13 else 'STOPPED SECONDS PER ARRIVAL',17,gray)
   if j==13:
    for n,(v,c) in enumerate([(64.03,gold),(34.37,mint)]):
     y=270+n*80;box(76,y,int(v*7),38,c);label(90,y+19,str(v),21,bg)
    label(76,470,'Stops per arrival increased from 2.29 to 3.37',22)
   elif j==6:
    for x,w,c in [(80,240,mint),(320,24,gold),(344,296,'#ff747a')]:d.rectangle((x,310,x+w,364),fill=c)
    for x,s in [(80,'0'),(310,'30'),(350,'33'),(610,'70 s')]:label(x,389,s,19)
    label(80,460,'At 55 s, the next green is 15 s away.',24)
   else:
    for n in range(3):
     y=275+86*n
     box(73,y-29,571,60,'#24504e' if n==k else '#102232')
     label(85,y,str(n+1),19,mint)
     fit(119,y,lines[j*3+n][-2],510,23,white if n==k else gray)
  label(709,216,['01    /    SETUP','02    /    PROCESS','03    /    TAKEAWAY'][k],19,mint)
  sz=28
  while True:
   words=textwrap.wrap(row[-1],width=int(850/sz))
   if len(words)*(sz+9)<278 and max(font(sz,True).getlength(x) for x in words)<520:break
   sz-=1
  for n,s in enumerate(words):label(708,265+n*(sz+9),s,sz,white,True)
  box(50,559,1180,97)
  fit(77,607,row[-2],1125,32,[gold,gold,mint][k])
  box(50,687,1180,6,panel);box(50,687,int(1180*(i+1)/48),6,mint)
  if j==0:
   static=im.copy()
   for z in range(35):
    im=static.copy();d=ImageDraw.Draw(im)
    for a,c in zip(routes,[gold,mint]):
     x,y=pt(loc(a,(k*35+z)*436/104));d.ellipse((x-9,y-9,x+9,y+9),fill=c,outline=white,width=2)
    save(sec/35)
  else:save(sec)
print(clock,flush=True)
out.with_suffix('.srt').write_text(''.join(subs),encoding='utf8')
(p/'list.txt').write_text('\n'.join(playlist)+f"\nfile 'card{len(playlist)-1}.png'\n")
subprocess.run([imageio_ffmpeg.get_ffmpeg_exe(),'-v','error','-y','-f','concat','-i',str(p/'list.txt'),'-i',str(p/'lecture.wav'),'-vf','fps=5','-c:v','libx264','-preset','veryfast','-crf','18','-pix_fmt','yuv420p','-c:a','aac','-b:a','96k','-movflags','+faststart',str(out)],check=True)
