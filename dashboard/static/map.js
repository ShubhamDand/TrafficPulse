const el = id => document.getElementById(id);
const statusText = text => { el('status').textContent = text; };
const fields = [el('start'), el('end')];
let map, geocoder, traffic, spherical, Route;
let mode = 0, revision = 0, departure = 0;
let routes = [], lines = [], signals = [];
const pins = [null, null];
const colors = ['#3155d5','#008368','#983d91','#bf6300'];

function choose(next) {
  mode = next;
  ['pin','finish','signal'].forEach((id,i) => el(id).classList.toggle('active',i === next));
}
function invalidate() {
  revision++;
  lines.forEach(line => line.setMap(null));
  routes = [];
  lines = [];
  el('results').replaceChildren();
  statusText('');
}
function pin(index, point) {
  pins[index]?.setMap(null);
  pins[index] = point ? new google.maps.Marker({
    map, position:point, label:index ? 'B' : 'A'
  }) : null;
}
fields.forEach((field,index) => {
  field.onfocus = () => choose(index);
  field.oninput = () => { invalidate(); if(map) pin(index,null); };
});
el('swap').onclick = () => {
  invalidate();
  [fields[0].value,fields[1].value] = [fields[1].value,fields[0].value];
  pins.reverse();
  pins.forEach((marker,i) => marker?.setLabel(i ? 'B' : 'A'));
};
el('pin').onclick = () => choose(0);
el('finish').onclick = () => choose(1);
el('signal').onclick = () => choose(2);
el('traffic').onclick = () => {
  traffic.setMap(traffic.getMap() ? null : map);
  el('traffic').classList.toggle('active',!!traffic.getMap());
};
el('clear').onclick = () => {
  signals.forEach(marker => marker.setMap(null));
  signals = [];
  render();
};

function fallback() {
  el('setup').open = true;
  el('go').textContent = 'Open Google Maps ↗';
  statusText('Connect a key for in-page route comparison.');
}
window.gm_authFailure = () => {
  map = null;
  el('preview').hidden = el('tools').hidden = true;
  fallback();
  statusText('Google rejected the key. Check its permissions and reload.');
};
window.initPulse = async () => {
  try {
    ({Route} = await google.maps.importLibrary('routes'));
    ({spherical} = await google.maps.importLibrary('geometry'));
    map = new google.maps.Map(el('map'),{
      center:{lat:18.525,lng:73.87},zoom:14,mapTypeControl:false,streetViewControl:false,
      fullscreenControl:false,clickableIcons:false
    });
    geocoder = new google.maps.Geocoder();
    traffic = new google.maps.TrafficLayer();
    el('preview').hidden = el('setup').hidden = true;
    el('tools').hidden = false;
    el('go').textContent = 'Find routes →';
    choose(0);
    statusText('Enter two places or click the map to set A and B.');
    map.addListener('click',({latLng}) => {
      if(mode === 2) {
        if(signals.some(m => spherical.computeDistanceBetween(m.getPosition(),latLng)<25)) return;
        signals.push(new google.maps.Marker({map,position:latLng,label:String(signals.length+1)}));
        render();
        return;
      }
      invalidate();
      pin(mode,latLng);
      fields[mode].value = latLng.toUrlValue(6);
      choose(1-mode);
    });
  } catch { map = null; fallback(); }
};
function connect(key) {
  const script = document.createElement('script');
  script.src = 'https://maps.googleapis.com/maps/api/js?' + new URLSearchParams({
    key,callback:'initPulse',loading:'async',v:'weekly'
  });
  script.onerror = fallback;
  document.head.append(script);
}
el('connect').onsubmit = event => {
  event.preventDefault();
  const input = el('connect').querySelector('input');
  connect(input.value.trim());
  input.value = '';
};

// Project each manually marked junction onto the nearest route segment.
function score(route) {
  const hits = [];
  signals.forEach((marker,index) => {
    const point = marker.getPosition();
    const scale = Math.cos(point.lat()*Math.PI/180);
    const xy = p => [(p.lng()-point.lng())*scale*111320,(p.lat()-point.lat())*111320];
    let length = 0, nearest = 35, hit;
    for(let i=1;i<route.path.length;i++) {
      const [x,y] = xy(route.path[i-1]);
      const [u,v] = xy(route.path[i]);
      const dx=u-x, dy=v-y, segment=Math.hypot(dx,dy);
      if(!segment) continue;
      const fraction = Math.max(0,Math.min(1,-(x*dx+y*dy)/(segment*segment)));
      const distance = Math.hypot(x+fraction*dx,y+fraction*dy);
      if(distance<nearest) {
        nearest=distance;
        hit={id:index+1,meters:length+segment*fraction,start:Math.abs(dx)>Math.abs(dy)?0:35};
      }
      length+=segment;
    }
    if(hit && hit.meters>35 && length-hit.meters>35) hits.push(hit);
  });
  let wait=0;
  for(const hit of hits.sort((a,b)=>a.meters-b.meters)) {
    const phase=(departure+hit.meters/8.333333+wait-hit.start+70)%70;
    hit.wait=phase<30?0:70-phase;
    wait+=hit.wait;
  }
  return {hits,wait,trip:route.distanceMeters/8.333333+wait};
}
function render() {
  if(!routes.length) return;
  const scores=routes.map(score);
  const covered=routes.length>1 && scores.every(s=>s.hits.length);
  const best=covered ? scores.reduce((a,b)=>b.wait<a.wait || (b.wait===a.wait && b.trip<a.trip)?b:a) : null;
  el('results').replaceChildren();
  statusText(routes.length===1?'Google returned one route.':covered?
    'Simulation using marked signals only. Assumes 30 km/h, 30 s green per axis, two 5 s transitions and synchronized 70 s cycles. Coverage is unverified.':
    'Mark intermediate signals on every route to simulate waits. Click within 35 m of the road. Google ETAs appear separately.');
  routes.forEach((route,i)=>{
    const result=scores[i];
    const selected=result===best;
    const color=selected?'#008368':i===1?'#64748b':colors[i];
    lines[i].setOptions({strokeColor:color,strokeWeight:selected?7:5,zIndex:selected?10:4-i});
    const card=document.createElement('article');
    card.style.setProperty('--route',color);
    const title=document.createElement('h3');
    title.textContent=(i?'Alternative '+i:'Google baseline')+(selected?' · TrafficPulse simulation pick':'');
    card.append(title);
    function row(text) {
      const p=document.createElement('p');
      p.textContent=text;
      card.append(p);
    }
    row('Google estimate · '+Math.ceil(route.durationMillis/60000)+' min · '+(route.distanceMeters/1000).toFixed(1)+' km');
    if(result.hits.length) row('Modeled wait '+result.wait.toFixed(1)+' s · '+result.hits.map(h=>'#'+h.id+' '+h.wait.toFixed(1)+'s').join(' / '));
    if(selected) row((scores[0].wait-result.wait).toFixed(1)+' s less modeled waiting than baseline');
    const focus=document.createElement('button');
    focus.textContent='Highlight route';
    focus.onclick=()=>lines.forEach((line,j)=>line.setOptions({zIndex:i===j?20:1,strokeOpacity:i===j?1:.4}));
    card.append(focus);
    el('results').append(card);
  });
}
el('trip').onsubmit=async event=>{
  event.preventDefault();
  const [origin,destination]=fields.map(f=>f.value.trim());
  if(!origin || !destination || origin===destination) return statusText('Choose two different places.');
  if(!map) {
    window.open('https://www.google.com/maps/dir/?'+new URLSearchParams({api:1,origin,destination,travelmode:'driving'}),'_blank','noopener');
    return;
  }
  invalidate();
  const token=revision;
  statusText('Finding driving routes…');
  try {
    const points=await Promise.all(fields.map(async (field,i)=>pins[i]?.getPosition() ||
      (await geocoder.geocode({address:field.value,bounds:map.getBounds()})).results[0].geometry.location));
    if(token!==revision) return;
    points.forEach((point,i)=>pin(i,point));
    const response=await Route.computeRoutes({
      origin:points[0],destination:points[1],travelMode:'DRIVING',routingPreference:'TRAFFIC_AWARE',
      computeAlternativeRoutes:true,fields:['path','distanceMeters','durationMillis','routeLabels']
    });
    if(token!==revision) return;
    if(!response.routes?.length) return statusText('No driving route found. Try different endpoints.');
    routes=response.routes.slice().sort((a,b)=>Number(b.routeLabels?.includes('DEFAULT_ROUTE'))-Number(a.routeLabels?.includes('DEFAULT_ROUTE')));
    const bounds=new google.maps.LatLngBounds();
    lines=routes.map(route=>{
      route.path.forEach(p=>bounds.extend(p));
      return new google.maps.Polyline({map,path:route.path,clickable:false});
    });
    map.fitBounds(bounds,85);
    departure=Math.floor(Date.now()/1000);
    render();
  } catch {
    if(token===revision) statusText('Could not load routes. Check the place names and your Geocoding and Routes API permissions.');
  }
};
const key=JSON.parse(el('config').textContent);
if(key) connect(key);
else fallback();
