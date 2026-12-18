const byId = id => document.getElementById(id);
const map = L.map('map', {zoomControl:false}).setView([18.522,73.863],14);
L.control.zoom({position:'topright'}).addTo(map);
L.tileLayer('https://tile.openstreetmap.org/{z}/{x}/{y}.png', {
  maxZoom:19, attribution:'© <a href="https://www.openstreetmap.org/copyright">OpenStreetMap contributors</a>'
}).addTo(map);
const places = new Map([
  ['Pune Railway Station',[18.5279,73.8741]],
  ['Shaniwar Wada',[18.5196,73.8553]],
  ['Blue Nile',[18.5219,73.879]],
  ['Deccan Gymkhana',[18.5167,73.8415]],
  ['Swargate',[18.5014,73.8636]],
  ['Aga Khan Palace',[18.5523,73.9015]],
  ['Saras Baug',[18.5016,73.8531]],
  ['Kothrud Depot',[18.5082,73.8076]]
]);
const fields = [byId('source'),byId('target')];
const pins = fields.map((field,i)=>{
  for (const name of places.keys()) field.add(new Option(name,name));
  field.selectedIndex=i;
  const icon=L.divIcon({html:i?'B':'A',className:'pin',iconSize:[34,34]});
  const marker=L.marker(places.get(field.value),{icon,draggable:true}).addTo(map);
  marker.on('dragend',()=>setPoint(i,marker.getLatLng()));
  field.onchange=()=>{marker.setLatLng(places.get(field.value)); reset(); fitPins()};
  return marker;
});
const layer=L.layerGroup().addTo(map);
let version=0, next=0;
function reset(){
  version++;
  stopReplay();
  layer.clearLayers();
  byId('cards').replaceChildren();
  byId('status').textContent='Compare routes to update this trip.';
}
function fitPins(){
  map.fitBounds(L.latLngBounds(pins.map(p=>p.getLatLng())),{padding:[50,50],maxZoom:16});
}
function setPoint(i,point){
  const name=point.lat.toFixed(5)+', '+point.lng.toFixed(5);
  if(!places.has(name)){
    places.set(name,[point.lat,point.lng]);
    fields.forEach(field=>field.add(new Option(name,name)));
  }
  fields[i].value=name;
  pins[i].setLatLng(point);
  reset();
}
map.on('click',e=>{
  setPoint(next,e.latlng);
  next=1-next;
  byId('hint').textContent=next?'Click the destination to set B':'Drag pins or click to set A again';
});
byId('swap').onclick=()=>{
  const names=fields.map(f=>f.value).reverse();
  fields.forEach((field,i)=>{field.value=names[i];pins[i].setLatLng(places.get(names[i]))});
  reset();
};
for(const id of ['goal','time','window']) byId(id).onchange=reset;
function duration(seconds){
  const tenths = Math.round(seconds*10);
  return Math.floor(tenths/600)+'m '+((tenths%600)/10).toFixed(1)+'s';
}
function display(data){
  const routes=[data.normal,data.smart];
  if(data.alternative) routes.push(data.alternative);
  const lines=routes.map((route,i)=>L.polyline(route.points,{
    color:['#ffb657','#50f0c3','#bd9aff'][i],weight:i?6:10,opacity:.92,interactive:false,
    dashArray:i===2?'8 8':null
  }).addTo(layer));
  map.fitBounds(lines[0].getBounds().extend(lines[1].getBounds()),{padding:[65,94],maxZoom:16});
  const signals=L.layerGroup().addTo(layer);
  function focus(i){
    signals.clearLayers();
    lines[i].bringToFront();
    lines.forEach((line,j)=>line.setStyle({weight:i===j?6:10,opacity:i===j?1:.65}));
    showLights(i);
  }
  routes.forEach((r,i)=>{
    const card=document.createElement('article');
    card.style.setProperty('--route',lines[i].options.color);
    card.tabIndex=0;
    card.setAttribute('role','button');
    card.innerHTML='<b>'+duration(r.total)+'</b><strong style="font-size:17px">'+
      ['Normal','TrafficPulse','Other route'][i]+'</strong><p>'+duration(r.drive)+' driving · '+(r.length/1000).toFixed(2)+' km · '+
      r.signals.length+' signals · '+r.wait.toFixed(1)+' s waiting</p>';
    card.onclick=()=>focus(i);
    card.onkeydown=e=>{if(e.key==='Enter')focus(i)};
    byId('cards').append(card);
  });
  startReplay(routes,layer,signals);
  focus(1);
  const saved=data.normal.total-data.smart.total;
  let message;
  if(data.same){
    message='Same route selected. ';
    if(!data.alternative) message+='Only one distinct route was found.';
    else if(!data.normal.signals.length) message+='No mapped signals on the baseline, so modeled waiting is zero.';
    else if(!data.normal.wait) message+='All baseline signals were green on arrival.';
    else message+='No evaluated alternative improved your selected preference.';
  }else{
    message=Math.abs(saved)<.05?'Equal estimated duration. Signal waiting reduced by '+(data.normal.wait-data.smart.wait).toFixed(1)+' s.':
      Math.abs(saved).toFixed(1)+' s '+(saved>0?'faster':'slower')+' overall with TrafficPulse.';
  }
  const info=document.createElement('p');
  info.textContent=data.count+' routes evaluated in '+data.elapsed.toFixed(2)+' s · C++ / OpenMP. Select a card to inspect its signals.';
  byId('cards').append(info);
  byId('status').textContent=message;
}
async function compare(event){
  event?.preventDefault();
  reset();
  const token=version;
  byId('status').textContent='Comparing Pune roads…';
  const [start,end]=fields.map(f=>places.get(f.value));
  try{
    const response=await fetch('/api/pune',{method:'POST',headers:{'Content-Type':'application/json'},
      body:JSON.stringify({start,end,clock:byId('time').value,window:byId('window').value,objective:byId('goal').value})});
    const data=await response.json();
    if(token!==version)return;
    if(!response.ok)throw Error(data.error);
    display(data);
  }catch(error){
    if(token===version) byId('status').textContent=error.message;
  }
}
byId('trip').onsubmit=compare;
fitPins();
compare();
