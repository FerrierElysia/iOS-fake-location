'use strict';
const PI=Math.PI, AXIS=6378245.0, EE=0.00669342162296594323;
let rawGaode=false;
const bands=new Map()
for(const shape of conversionAreas)for(const ring of shape){
 for(let i=1;i<ring.length;i++){
  const [[x,y],[u,v]]=[ring[i-1],ring[i]]
  for(let k=Math.floor(Math.min(y,v)*10);k<=Math.floor(Math.max(y,v)*10);k++){
   if(!bands.has(k))bands.set(k,[])
   bands.get(k).push([x,y,u,v])
  }
 }
}
function outOfChina(lat,lng){
 if(rawGaode)return true;
 let inside=false
 for(const [x,y,u,v] of bands.get(Math.floor(lat*10))||[])
  if((y>lat)!==(v>lat)&&lng<(u-x)*(lat-y)/(v-y)+x)inside=!inside;
 return !inside
}
function tLat(x,y){let r=-100+2*x+3*y+0.2*y*y+0.1*x*y+0.2*Math.sqrt(Math.abs(x));
  r+=(20*Math.sin(6*x*PI)+20*Math.sin(2*x*PI))*2/3;
  r+=(20*Math.sin(y*PI)+40*Math.sin(y/3*PI))*2/3;
  r+=(160*Math.sin(y/12*PI)+320*Math.sin(y*PI/30))*2/3;return r;}
function tLng(x,y){let r=300+x+2*y+0.1*x*x+0.1*x*y+0.1*Math.sqrt(Math.abs(x));
  r+=(20*Math.sin(6*x*PI)+20*Math.sin(2*x*PI))*2/3;
  r+=(20*Math.sin(x*PI)+40*Math.sin(x/3*PI))*2/3;
  r+=(150*Math.sin(x/12*PI)+300*Math.sin(x/30*PI))*2/3;return r;}
function wgs2gcj(lat,lng){
  if(outOfChina(lat,lng))return [lat,lng];
  let dLat=tLat(lng-105,lat-35), dLng=tLng(lng-105,lat-35);
  const rad=lat/180*PI; let m=Math.sin(rad); m=1-EE*m*m; const sm=Math.sqrt(m);
  dLat=(dLat*180)/((AXIS*(1-EE))/(m*sm)*PI);
  dLng=(dLng*180)/(AXIS/sm*Math.cos(rad)*PI);
  return [lat+dLat,lng+dLng];
}
function gcj2wgs(lat,lng){
  if(outOfChina(lat,lng))return [lat,lng];
  let wlat=lat,wlng=lng;
  for(let i=0;i<3;i++){const g=wgs2gcj(wlat,wlng);wlat+=lat-g[0];wlng+=lng-g[1];}
  return [wlat,wlng];
}
function hav(a,b,c,d){const R=6371000,p1=a*PI/180,p2=c*PI/180;
  const dp=p2-p1,dl=(d-b)*PI/180;
  const h=Math.sin(dp/2)**2+Math.cos(p1)*Math.cos(p2)*Math.sin(dl/2)**2;
  return 2*R*Math.asin(Math.min(1,Math.sqrt(h)));}

let source='grid',tiles=null,pts=[],current=null,tool='pan',dirty=false,historyPts=[],activePos=null;
const map=L.map('map',{zoomControl:false,attributionControl:false,worldCopyJump:true,preferCanvas:true}).setView([31.231,121.473],15);
L.control.attribution({prefix:'Leaflet'}).addTo(map);L.control.scale({imperial:false,maxWidth:96}).addTo(map);
const grid=L.gridLayer({tileSize:256,attribution:'WGS-84'});
grid.createTile=function(c){
 const el=document.createElement('canvas');el.width=el.height=512;
 const ctx=el.getContext('2d');ctx.scale(2,2);
 ctx.fillStyle='#edf3fa';ctx.fillRect(0,0,256,256);
 for(let i=0;i<256;i+=32){
  ctx.fillStyle=i%128?'#dfe8f2':'#d2e0ee';ctx.fillRect(i,0,1,256);ctx.fillRect(0,i,256,1);
 }
 ctx.fillStyle='#b6cbdf';for(let i=0;i<256;i+=128)for(let j=0;j<256;j+=128)ctx.fillRect(i,j,3,3);
 let p=map.unproject([c.x*256,c.y*256],c.z).wrap();
 ctx.font='11px Consolas';ctx.fillStyle='#93a9c0';ctx.fillText(p.lat.toFixed(4)+'°  '+p.lng.toFixed(4)+'°',8,19);
 return el;
};
let routesLayer=L.layerGroup().addTo(map),travel=null,cursor=null,track=[],lengths=[],dist=0;
function project(p){return source==='gaode'?wgs2gcj(...p):p.slice()}
function real(p){const q=p.wrap();return source==='gaode'?gcj2wgs(q.lat,q.lng):[q.lat,q.lng]}
function mapSource(s){
 if(state.offline&&s!=='grid')return notify('当前为离线演练');
 const center=real(map.getCenter()); source=s;
 if(tiles)map.removeLayer(tiles);
 let fail=0,ok=0;
 tiles=s==='grid'?grid:s==='gaode'?L.tileLayer('https://webrd0{s}.is.autonavi.com/appmaptile?lang=zh_cn&size=1&scale=1&style=8&x={x}&y={y}&z={z}',{subdomains:'1234',maxZoom:18,attribution:'© 高德地图'}):L.tileLayer('https://tile.openstreetmap.org/{z}/{x}/{y}.png',{maxZoom:19,attribution:'© OpenStreetMap contributors'});
 if(s!=='grid'){
  let layer=tiles;
  function fallback(){
   if(tiles!==layer||ok||!fail)return;
   notify('在线底图不可用，已切回坐标网格');mapSource('grid')
  }
  // Keep previous successful views from masking later connection failures.
  layer.on('loading',()=>{ok=0;fail=0})
   .on('tileload',()=>ok++)
   .on('tileerror',()=>{if(++fail>=5&&!ok)setTimeout(fallback,100)})
   .on('load',()=>{if(fail&&!ok)setTimeout(fallback,0)});
 }
 $('mapName').textContent={grid:'坐标网格',gaode:'高德地图',osm:'OpenStreetMap'}[s];
 map.setView(project(center),Math.min(18,map.getZoom()),{animate:false});tiles.addTo(map);draw();paint(state)
}
let lastWidth=0;
new ResizeObserver(()=>{
 const w=$('stage').clientWidth;map.invalidateSize({pan:false});
 if(lastWidth&&Math.abs(w-lastWidth)>90&&pts.length>1&&tool==='pan'&&!activePos)fit();
 lastWidth=w
}).observe($('stage'));
function fit(){
 if(track.length>1)map.fitBounds(track,{paddingTopLeft:[65,112],paddingBottomRight:[78,105],maxZoom:18,animate:false});
 else if(pts.length||activePos)map.setView(project(pts[0]||activePos),16);
}
function chip(p,label,kind){
 L.marker(p,{interactive:false,icon:L.divIcon({className:'pinLabel '+kind,html:label,iconSize:[30,30]})}).addTo(routesLayer)
}
function remember(){
 if(historyPts.length>=24)historyPts.shift();historyPts.push(pts.map(p=>p.slice()));dirty=stale=true;
}
function canEdit(){
 if(state.playing||state.paused||running){notify('停止播放并等待操作完成后可以编辑路线');return false}
 return true
}
function draw(){
 routesLayer.clearLayers();lengths=[0];dist=0;
 const loop=$('loop').checked,shape=pts.slice();
 if(loop&&shape.length>=2)shape.push(pts[0]);
 track=[];
 for(let i=0;i<shape.length;i++){
  let p=project(shape[i]);
  if(i){
   dist+=hav(...shape[i-1],...shape[i]);lengths.push(dist);
   p[1]+=360*Math.round((track[i-1][1]-p[1])/360)
  }
  track.push(p)
 }
 if(pts.length>=2){
  const style={interactive:false,weight:5,color:'#2563df',lineJoin:'round'};
  L.polyline(track,{...style,weight:9,color:'#fff',opacity:.88}).addTo(routesLayer);
  L.polyline(track.slice(0,pts.length),style).addTo(routesLayer);
  if(tool==='pan'&&pts.length<200){
   for(let i=1;i<pts.length;i++){
    const a=map.latLngToLayerPoint(track[i-1]),b=map.latLngToLayerPoint(track[i]);
    if(a.distanceTo(b)<85)continue;
    const deg=Math.atan2(b.y-a.y,b.x-a.x)*180/Math.PI;
    L.marker(map.layerPointToLatLng(a.add(b).divideBy(2)),{interactive:false,icon:L.divIcon({className:'dir',html:'<span style="transform:rotate('+deg+'deg)">›</span>',iconSize:[16,16]})}).addTo(routesLayer)
   }
  }
  if(loop)L.polyline(track.slice(-2),{...style,dashArray:'7 7',color:'#6587ec'}).addTo(routesLayer);
 }
 if(tool==='edit'){
  for(let i=0;i<pts.length;i++){
   if(pts.length>500&&!map.getBounds().contains(track[i]))continue;
   if(pts.length>900 && i%Math.ceil(pts.length/900)!==0 && map.getZoom()<17)continue;
   const m=L.marker(track[i],{draggable:true,icon:L.divIcon({className:'node',iconSize:[14,14]})}).addTo(routesLayer);
   m.on('dragstart',remember);
   m.on('dragend',()=>{pts[i]=real(m.getLatLng());draw()});
   m.on('click',()=>{remember();pts.splice(i,1);draw()})
  }
 }else if(pts.length){
  if(pts.length<=150)track.slice(1,pts.length-1).forEach(p=>L.circleMarker(p,{radius:3.5,interactive:false,color:'#3260df',weight:2,fillColor:'#fff',fillOpacity:1}).addTo(routesLayer));
  if(pts.length>1&&map.latLngToLayerPoint(track[0]).distanceTo(map.latLngToLayerPoint(track[pts.length-1]))>28)chip(track[pts.length-1],'终','end');
  chip(track[0],'起','')
 }
 $('title').textContent=(current?.name||'手绘路线')+(dirty?' *':'');
 $('meta').textContent=pts.length+' 个点 · '+(dist>=1000?(dist/1000).toFixed(2)+' km':Math.round(dist)+' m')+(loop?' / 圈':'');
 $('undo').disabled=!historyPts.length;$('empty').disabled=!pts.length;
 $('save').disabled=$('export').disabled=pts.length<2;
 paint(state)
}
function paint(s){
 if(travel){map.removeLayer(travel);travel=null}
 if(!stale&&s.route&&s.progress>0&&track.length>1){
  const covered=s.progress*dist;let i=1;
  while(i<lengths.length-1&&lengths[i]<covered)i++;
  let a=track[i-1],b=track[i],f=(covered-lengths[i-1])/Math.max(.0001,lengths[i]-lengths[i-1]);
  travel=L.polyline([...track.slice(0,i),[a[0]+f*(b[0]-a[0]),a[1]+f*(b[1]-a[1])]],{weight:5,color:'#039779',interactive:false}).addTo(map)
 }
 activePos=s.lat==null?null:[s.lat,s.lng];
 if(activePos){
  const p=project(activePos);
  if(!cursor)cursor=L.circleMarker(p,{radius:9,color:'#fff',fillColor:'#fe682d',weight:3,fillOpacity:1,interactive:false}).addTo(map);
  cursor.setLatLng(p);cursor.bringToFront();
  $('position').textContent='WGS-84   '+activePos.map(n=>n.toFixed(6)).join(', ')
 }else{
  if(cursor){map.removeLayer(cursor);cursor=null}
  $('position').textContent='WGS-84'
 }
}
function useTool(m){
 if((m==='edit'||m==='draw')&&!canEdit())return;
 tool=m;document.querySelectorAll('[data-tool]').forEach(b=>b.classList.toggle('chosen',b.dataset.tool===m));
 map.dragging[m==='draw'?'disable':'enable']();map.getContainer().style.cursor=['set','draw'].includes(m)?'crosshair':'';
 $('mapHint').textContent={pan:'拖动平移 · 滚轮缩放',draw:'点选追加拐点，按住拖画可连续追加',edit:'拖动节点调整位置，单击节点删除，点击空白处插入',set:state.preview?'点击地图预览单个位置':'点击地图会设置手机位置'}[m];
 draw()
}
document.querySelectorAll('[data-tool]').forEach(b=>b.onclick=()=>useTool(b.dataset.tool));
function appendPoint(p){
 if(pts.length>=20000){notify('路线已达 20,000 个点');return}
 if(!pts.length||hav(...pts.at(-1),...p)>=.5)pts.push(p)
}
let drawing=false,drawId=0;
map.on('mousedown',e=>{if(tool==='draw'&&e.originalEvent.button===0&&canEdit()){drawing=true;remember();appendPoint(real(e.latlng));draw()}});
map.on('mousemove',e=>{if(drawing){appendPoint(real(e.latlng));if(!drawId)drawId=requestAnimationFrame(()=>{drawId=0;draw()})}});
window.addEventListener('mouseup',()=>{if(drawing){drawing=false;draw()}});window.addEventListener('blur',()=>drawing=false);
map.on('click',e=>{
 if(tool==='set')setPoint(real(e.latlng));
 if(tool==='edit'&&canEdit()){
  const p=real(e.latlng);
  if(pts.length>=20000)return notify('达到 20,000 个点上限');
  let best=Infinity,index=pts.length;
  for(let i=1;i<track.length;i++){
   const d=L.LineUtil.pointToSegmentDistance(e.layerPoint,map.latLngToLayerPoint(track[i-1]),map.latLngToLayerPoint(track[i]));
   if(d<best){best=d;index=i}
  }
  remember();pts.splice(index,0,p);draw()
 }
});
map.on('moveend',()=>{if(tool==='edit'||tool==='pan')draw()});
$('plus').onclick=()=>map.zoomIn();$('minus').onclick=()=>map.zoomOut();$('fit').onclick=fit;
$('undo').onclick=()=>{if(historyPts.length&&canEdit()){pts=historyPts.pop();dirty=stale=true;draw()}};
$('empty').onclick=()=>{if(pts.length&&canEdit()){remember();pts=[];draw()}};
document.addEventListener('keydown',e=>{
 if(e.ctrlKey&&e.key.toLowerCase()==='z'&&!$('modal').open&&!e.target.matches('input'))$('undo').click()
});
