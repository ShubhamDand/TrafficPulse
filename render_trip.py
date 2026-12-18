from optimizer.pune import route_pune,network
from PIL import Image, ImageDraw, ImageFont
from functools import lru_cache
import subprocess, imageio_ffmpeg, math,json
from pathlib import Path
out=Path("output/TrafficPulse.mp4")
out.parent.mkdir(exist_ok=True)
r=route_pune(dict(start=[18.5279,73.8741],end=[18.5196,73.8553],window="09:15:00",clock="09:15"))
routes=[r['normal'],r['smart']]
print([(a['total'],a['signals']) for a in routes],flush=True)
report=json.loads(Path('results/d327d28a058d4f4b96f121119a673bb7/report.json').read_text())
bg='#091622'; mint='#58efc2'; gold='#ffb555'; white='#f2f7fc'; gray='#a6bed0'; panel='#142a3b'
@lru_cache(None)
def font(s,b):
 return ImageFont.truetype('C:/Windows/Fonts/'+('segoeuib' if b else 'segoe')+'.ttf',s)
def label(x,y,msg,size=25,color=white,b=True):
 d.text((x,y),msg,font=font(size,b),fill=color,anchor='lm')
def box(x,y,w,h,c=panel):
 d.rounded_rectangle((x,y,x+w,y+h),radius=min(14,h//2),fill=c)
points=sum([a['points'] for a in routes],[])
ys,xs=zip(*points)
cx=(min(xs)+max(xs))/2;cy=(min(ys)+max(ys))/2
scale=min(690/(max(xs)-min(xs)),344/(max(ys)-min(ys)))
def xy(p):return (450+(p[1]-cx)*scale,344-(p[0]-cy)*scale/.948)
base=Image.new('RGB',(1280,720),bg);d=ImageDraw.Draw(base)
box(48,114,808,455,'#102436')
for _,_,e in network().edges(data=True):
 pts=list(map(xy,e['shape']))
 if all(55<x<849 and 122<y<560 for x,y in pts):d.line(pts,'#304658',3 if e['name'] else 2)
def loc(a,t):
 start=0;now=0
 waits={i:w for i,_,w in a['signals']}
 for sec,offset,end in a['segments']:
  if t<now+sec:
   pts=list(map(xy,a['points'][start:end+1]))
   lengths=[math.dist(p,q) for p,q in zip(pts,pts[1:])]
   remain=sum(lengths)*(t-now)/sec
   for p,q,l in zip(pts,pts[1:],lengths):
    if remain<=l and l:return tuple(p[k]+(q[k]-p[k])*remain/l for k in (0,1))
    remain-=l
  now+=sec+waits.get(end,0)
  if t<now:return xy(a['points'][end])
  start=end
 return xy(a['points'][-1])
proc=subprocess.Popen([imageio_ffmpeg.get_ffmpeg_exe(),'-loglevel','error','-y','-f','rawvideo','-pix_fmt','rgb24','-s','1280x720','-r','24','-i','-','-c:v','libx264','-preset','veryfast','-crf','18','-pix_fmt','yuv420p','-movflags','+faststart',str(out)],stdin=subprocess.PIPE)
for frame in range(48*24):
 t=frame/24
 im=base.copy() if t<26 else Image.new('RGB',(1280,720),bg)
 d=ImageDraw.Draw(im)
 label(50,53,'TrafficPulse',36,mint)
 label(935,53,'PUNE    /    HPC–AI DEMO',22,gray)
 box(48,682,1184,5,panel);box(48,682,int(1184*t/48)+1,5,mint)
 if t<26:
  elapsed=max(0,min(436,(t-5)*436/19))
  for i,(a,col) in enumerate(zip(routes,[gold,mint])):
   pts=list(map(xy,a['points']))
   d.line(pts,col,11 if not i else 5,joint='curve')
   for _,offset,j in a['segments']:
    if offset==None:continue
    x,y=pts[j];phase=(33300+elapsed-offset)%70
    box(x-11,y-42,22,42,'#03090e')
    for k,c in enumerate(['#ff505d','#ffd353',mint]):
     yy=y-34+k*13
     d.ellipse((x-5,yy-5,x+5,yy+5),fill=c if k==(2 if phase<30 else 1 if phase<33 else 0) else '#324558')
  for j,s in [(0,'A'),(-1,'B')]:
   x,y=pts[j];label(x-6,y+27,s,23)
  for i,a in enumerate(routes):
   x,y=loc(a,elapsed);y+=9 if i else -9
   d.ellipse((x-11,y-11,x+11,y+11),fill=[gold,mint][i],outline=white,width=3)
  label(64,545,'© OpenStreetMap contributors  •  ODbL',15,gray)
  label(890,143,'Pune Railway Station',28)
  label(890,190,'to Shaniwar Wada',28)
  label(890,243,'Departure    09:15',23,gray)
  for i,a in enumerate(routes):
   y=310+i*105
   label(890,y,['Normal','TrafficPulse'][i],25,[gold,mint][i])
   label(890,y+40,('Arrived  ' if elapsed>=a['total'] else 'Elapsed  ')+f"{min(elapsed,a['total']):.1f} s",26)
  label(890,533,'Simulated signal timings',21,gray)
  msg='Choose A and B, then compare routes.' if t<5 else 'Orange follows the shortest driving time. Mint includes signal waits.' if t<14 else 'Each red light delays the car until its next green.' if t<23 else 'TrafficPulse reaches B first on this trip.'
  label(50,621,msg,30)
 elif t<33:
  label(55,146,'How the route search works',49)
  label(55,230,'NetworkX finds possible paths on Pune roads.',32,gray)
  for i in range(4):
   x=55+i*296;box(x,307,270,123)
   label(x+24,354,'CPU thread '+str(i+1),28)
   box(x+22,397,int(220*min(1,max(.01,(t-26-i*.28)/3))),7,mint)
  label(55,506,'C++ and OpenMP score route candidates in parallel.',33,mint)
  label(55,586,'Fastest arrival = driving time + signal waiting time',30)
 else:
  lab=t>=40;start=40 if lab else 33
  label(55,141,'Signal lab  /  Stopped time per arrival' if lab else 'Route comparison  /  Estimated trip time',43)
  vals=[report[k]['wait'] for k in ['baseline','optimized']] if lab else [a['total'] for a in routes]
  for i,v in enumerate(vals):
   y=235+140*i
   label(55,y,(['Fixed signals','Genetic algorithm'] if lab else ['Normal','TrafficPulse'])[i],29)
   box(55,y+37,880,34)
   box(55,y+37,int(880*v/vals[0]*min(1,max(.01,(t-start)/1.3))),34,[gold,mint][i])
   label(967,y+50,f'{v:.2f} s' if lab else f'{v:.1f} s',38)
  label(55,539,'46.3% less stopped time per arrival' if lab else '18.5 seconds saved on this simulated trip',40,mint)
  label(55,612,'Grid experiment: 37 plans, 3 seeds. Stops per arrival rose from 2.29 to 3.37.' if lab else 'Historical Alankar demand  •  11 January 2023  •  Modeled signal cycles',25,gray)
 proc.stdin.write(im.tobytes())
proc.stdin.close()
assert proc.wait()==0
print(out.stat().st_size)
