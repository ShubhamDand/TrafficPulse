const $=s=>document.querySelector(s), names=['baseline','optimized'];
let frames,plans,t=0,playing=false,version=0;
function draw(fraction=1){
 $('output').value=t+' s';
 $('input').value=t;
 document.querySelectorAll('article canvas').forEach((canvas,i)=>{
  const c=canvas.getContext('2d'),p=plans[i],n=p.size,u=800/(n+1);
  function box(x,y,w,h,color){c.fillStyle=color;c.fillRect(x-w/2,y-h/2,w,h)}
  box(400,400,800,800,'#203e40');
  for(let j=1;j<=n;j++){
   box(400,j*u,800,23,'#101c27');box(j*u,400,23,800,'#101c27');
   for(let k=1;k<=n;k++)box(j*u-u/2,k*u-u/2,u-38,u-38,(j+k)%4?'#365458':'#356553');
  }
  for(const [lane,id,x,speed] of frames[i][t]){
   const previous=prior[i]?.get(lane+','+id) ?? x;
   let a=Math.floor(lane/n),l=(lane%n+1)*u+(a%2?5:-5),v=(previous+(x-previous)*fraction+.5)*u/p.spacing;
   if(a%2)v=800-v;
   box(a<2?v:l,a<2?l:v,a<2?6:4,a<2?4:6,speed?'#d0f6ff':'#ffb25f');
  }
  for(let x=0;x<n;x++)for(let y=0;y<n;y++){
   let phase=((t-p.offset-p.progression*(x+y))%p.cycle+p.cycle)%p.cycle;
   function light(v,g){return v>=0&&v<g?'#62ffae':v>=g&&v<g+3?'#ffdb57':'#ff606b'}
   box((x+1)*u-16,(y+1)*u-16,9,9,light(phase,p.green));
   box((x+1)*u-5,(y+1)*u-16,9,9,light(phase-p.green-5,p.cycle-p.green-10));
  }
 });
}
function play(on){playing=on;$('#play').textContent=on?'Pause':'Play'}
let prior=[], last=0, progress=0;
function animate(now){
 if(playing){
   progress+=Math.min(100,now-last)/250;
   if(progress>=1){
     progress-=1;
     prior=frames.map(series=>new Map(series[t].map(([lane,id,x])=>[lane+','+id,x])));
     t=(t+1)%frames[0].length;
     if(!t) prior=[];
   }
   draw(progress);
 }
 last=now;
 requestAnimationFrame(animate);
}
requestAnimationFrame(animate);
$('#play').onclick=()=>play(!playing);
$('input').oninput=e=>{play(false);prior=[];progress=0;t=+e.target.value;draw()};
async function get(url,options){let r=await fetch(url,options);if(!r.ok)throw Error('Request failed ('+r.status+'). Check the Flask terminal.');return r.json()}
async function load(id,form){
 const token=++version;
 play(false);$('section').hidden=true;$('form button').disabled=true;
 $('#status').textContent=form?'Searching signal plans…':'Reading experiment…';
 try{
  let r=form?await get('/run',{method:'POST',body:new FormData(form)}):await get('/data/'+id+'/report');
  let url='/data/'+r.id+'/';
  let data=await Promise.all(names.map(k=>get(url+k)));
  if(token!==version)return;
  prior=[];progress=0;frames=data;plans=names.map(k=>r[k].plan);t=0;
  if(form)$('#saved').add(new Option(r.id.slice(0,10),r.id),1);
  $('#saved').value=r.id;
  $('#status').textContent=[r.window,r.mode,r.history.at(-1).plans+' plans',r.elapsed.toFixed(2)+' s search',r.seeds.length+' seeds'].join('  ·  ');
  document.querySelectorAll('.stats').forEach((el,i)=>{let p=plans[i];el.textContent='Green H/V '+p.green+'/'+(p.cycle-p.green-10)+' s · Offset '+p.offset+' s · Step '+p.progression+' s'});
  let rows=[['Stopped seconds / arrival','wait',1],['Stops / arrival','stops',1],['Completed (%)','completion',100],['Mean trip (s)','trip',1]];
  $('#metrics').innerHTML='<table><tr><th>Measure</th><th>Fixed</th><th>GA</th><th>GA − fixed</th></tr>'+rows.map(([label,k,m])=>{
   let [a,b]=names.map(n=>r[n][k]);return '<tr><td>'+label+'</td>'+[a,b,a==null||b==null?null:b-a].map(v=>'<td>'+(v==null?'—':(v*m).toFixed(2))+'</td>').join('')+'</tr>'
  }).join('')+'</table>';
  $('#download').href=url+'report';$('#download').download='report.json';
  Chart.getChart('fitness')?.destroy();
  new Chart($('#fitness'),{type:'line',data:{labels:r.history.map(h=>'Round '+h.generation),
    datasets:[{label:'Best score (lower is better)',data:r.history.map(h=>h.fitness),borderColor:'#60ebc1',pointRadius:5}]},
    options:{maintainAspectRatio:false,color:'#bccedf',interaction:{intersect:false,mode:'index'}}});
  $('input').max=frames[0].length-1;$('section').hidden=false;draw();play(true);
 }catch(e){$('#status').textContent=e.message}finally{$('form button').disabled=false}
}
$('form').onsubmit=e=>{e.preventDefault();load(null,e.target)};
$('#saved').onchange=e=>{if(e.target.value)load(e.target.value)};
if($('#saved').options.length>1)load($('#saved').options[1].value);
