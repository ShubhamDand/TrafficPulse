let frameId, trips=[], lamps=[], signalGroup, clockStart, elapsed, playing;
const control=id=>document.getElementById(id);
function stopReplay(){
  cancelAnimationFrame(frameId);
  trips=[];
  lamps=[];
  control('dock').hidden=true;
}
function marker(point,html,size,group,z){
  const icon=L.divIcon({className:'replay',html,iconSize:size});
  return L.marker(point,{icon,zIndexOffset:z,interactive:false}).addTo(group);
}
function prepare(route,index,layer){
  const points=route.points.map(p=>L.latLng(p));
  const ends=[0];
  let start=0,time=0;
  const waits=new Map(route.signals.map(([i,a,w])=>[i,w]));
  for(const [seconds,phase,end] of route.segments){
    const distance=[0];
    for(let i=start+1;i<=end;i++){
      distance.push(distance.at(-1)+points[i].distanceTo(points[i-1]));
    }
    for(let i=start+1;i<=end;i++){
      ends.push(time+seconds*distance[i-start]/(distance.at(-1)||1));
    }
    time+=seconds+(waits.get(end)||0);
    start=end;
  }
  const paint=index?'#50f0c3':'#ffb657';
  const car=marker(points[0],'<div class="vehicle" style="--paint:'+paint+'"></div>',[26,14],layer,1200+index);
  return {points,ends,waits,car,route};
}
function showLights(index){
  signalGroup.clearLayers();
  const route=trips[index].route;
  lamps=route.segments.filter(s=>s[1]!==null).map(([,offset,i])=>{
    const icon=L.divIcon({className:'replay',iconSize:[41,17],iconAnchor:[20,34],
      html:'<div class="lamp"><i></i><i></i><i></i></div>'});
    const light=L.marker(route.points[i],{icon,zIndexOffset:1500}).addTo(signalGroup);
    light.bindTooltip('Modeled signal');
    return {light,offset};
  });
  paintFrame();
}
function paintFrame(){
  for(const {points,ends,waits,car,route} of trips){
    let i=1;
    while(i<ends.length-1 && elapsed>=ends[i]) i++;
    const begin=ends[i-1]+(waits.get(i-1)||0);
    const f=elapsed>=route.total?1:Math.max(0,Math.min(1,(elapsed-begin)/(ends[i]-begin||1)));
    const a=points[i-1],b=points[i];
    car.setLatLng([a.lat+(b.lat-a.lat)*f,a.lng+(b.lng-a.lng)*f]);
    car.getElement().firstChild.style.transform='rotate('+Math.atan2(a.lat-b.lat,(b.lng-a.lng)*.948)+'rad)';
  }
  for(const {light,offset} of lamps){
    const phase=(clockStart+elapsed+70-offset)%70;
    const state=phase<30?'green':phase<33?'yellow':'red';
    const remaining=phase<30?30-phase:phase<33?33-phase:70-phase;
    light.getElement().firstChild.className='lamp '+state;
    light.setTooltipContent(state+' · '+Math.ceil(remaining)+' s remaining');
  }
  control('seek').value=elapsed;
  control('timer').value=Math.floor(elapsed/60)+':'+String(Math.floor(elapsed%60)).padStart(2,'0');
}
function startReplay(routes,layer,signals){
  stopReplay();
  signalGroup=signals;
  trips=routes.map((r,i)=>prepare(r,i,layer));
  if(routes.length>2) trips[2].car.setOpacity(0);
  const [hour,minute]=control('time').value.split(':').map(Number);
  clockStart=hour*3600+minute*60;
  const limit=Math.max(routes[0].total,routes[1].total);
  elapsed=0;
  control('seek').max=limit;
  control('dock').hidden=false;
  function play(on){
    playing=on;
    control('toggle').textContent=on?'Pause':elapsed>=limit?'Replay':'Play';
  }
  control('toggle').onclick=()=>{
    if(elapsed>=limit)elapsed=0;
    play(!playing);
  };
  control('seek').oninput=e=>{elapsed=Number(e.target.value);play(false);paintFrame()};
  play(true);
  let previous=performance.now();
  function tick(now){
    if(playing){
      elapsed=Math.min(limit,elapsed+Math.min(100,now-previous)*Number(control('speed').value)/1000);
      paintFrame();
      if(elapsed>=limit)play(false);
    }
    previous=now;
    frameId=requestAnimationFrame(tick);
  }
  frameId=requestAnimationFrame(tick);
}
control('expand').onclick=()=>{
  document.body.classList.toggle('wide');
  map.invalidateSize();
};
document.addEventListener('keydown',event=>{
  if(event.key==='Escape' && document.body.classList.contains('wide'))control('expand').click();
});
