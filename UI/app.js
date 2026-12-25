'use strict'
const $=id=>document.getElementById(id),all=s=>[...document.querySelectorAll(s)]
const bridge=window.webkit?.messageHandlers?.phone
const icons={
 menu:'M4 6h16M4 12h12M4 18h16',search:'M17 10a7 7 0 1 1-14 0 7 7 0 1 1 14 0M15 15l6 6',
 layers:'M2 8l10-5 10 5-10 5zM2 12l10 5 10-5M2 16l10 5 10-5',
 focus:'M4 9V4h5M15 4h5v5M20 15v5h-5M9 20H4v-5M15 12a3 3 0 1 0-6 0 3 3 0 1 0 6 0',
 book:'M5 6v14h13M8 3h12v14H8zM11 7h6M11 11h4',
 tune:'M4 6h6m4 0h6M4 12h11m4 0h1M4 18h2m4 0h10M10 4h4v4h-4zM15 10h4v4h-4zM6 16h4v4H6z',
 nav:'M3 11l18-8-8 18-2-8z',star:'M12 3l2.8 5.7 6.3.9-4.6 4.5 1.1 6.2-5.6-3-5.6 3 1.1-6.2-4.6-4.5 6.3-.9z',
 loop:'M4 11V9a4 4 0 0 1 4-4h12m-3-3 3 3-3 3M20 13v2a4 4 0 0 1-4 4H4m3 3-3-3 3-3',
 save:'M4 3h13l4 4v14H4zM8 3v6h8V3M8 21v-8h9v8',undo:'M8 5l-5 5 5 5M3 10h11a6 6 0 0 1 6 6v3',
 redo:'M16 5l5 5-5 5M21 10H10a6 6 0 0 0-6 6v3',close:'M6 6l12 12M6 18L18 6',
 pen:'M3 21l2-6L17 3l4 4L9 19zM14 6l4 4',nodes:'M3 4h6v6H3zM15 14h6v6h-6zM9 7h9v7',
 pan:'M12 2v20M2 12h20M9 5l3-3 3 3M9 19l3 3 3-3M5 9l-3 3 3 3M19 9l3 3-3 3',
 pin:'M19 10c0 5-7 12-7 12S5 15 5 10a7 7 0 0 1 14 0M14 10a2 2 0 1 0-4 0 2 2 0 1 0 4 0',
 play:'M6 4l14 8-14 8z',pause:'M8 5v14M16 5v14',stats:'M5 19v-5M12 19V5M19 19v-9',
 link:'M10 14a5 5 0 0 1 0-7l3-3a5 5 0 0 1 7 7l-2 2M14 10a5 5 0 0 1 0 7l-3 3a5 5 0 0 1-7-7l2-2'
}
function icon(k){let e=document.createElementNS('http://www.w3.org/2000/svg','svg');e.setAttribute('class','icon');e.setAttribute('viewBox','0 0 24 24');e.setAttribute('aria-hidden','true');let p=document.createElementNS(e.namespaceURI,'path');p.setAttribute('d',icons[k]);e.append(p);return e}
all('[data-icon]').forEach(b=>b.prepend(icon(b.dataset.icon)))
function el(tag,t,cls){const e=document.createElement(tag);if(t!=null)e.textContent=t;if(cls)e.className=cls;return e}
function row(parent,name,sub,ic,fn,buttons=[]){
 const entry=el('div',null,'item'),b=el('button'),label=el('span',name);if(sub)label.append(el('small',sub))
 if(ic)b.append(icon(ic));b.append(label);b.onclick=fn;entry.append(b)
 for(const [t,run] of buttons){let x=el('button',t);x.onclick=run;entry.append(x)}
 parent.append(entry);return b
}
let noticeID
function local(t){
 if(!t)return
 $('message').textContent=t
 $('note').hidden=true;clearTimeout(noticeID)
 if(!document.querySelector('dialog[open]')){$('note').textContent=t;$('note').hidden=false;noticeID=setTimeout(()=>$('note').hidden=true,3200)}
}
function close(id){if($(id).open)$(id).close()}
function show(id){$('note').hidden=true;if(!$(id).open){$(id).showModal();$(id).scrollTop=0}}
function leave(){for(let d of all('dialog[open]'))d.close()}
function openOnly(id){leave();show(id)}
all('[data-close]').forEach(b=>b.onclick=()=>b.closest('dialog').close())
all('dialog').forEach(d=>d.addEventListener('click',e=>{if(e.target!==d)return;let r=d.getBoundingClientRect();if(e.clientX<r.left||e.clientY<r.top||e.clientX>r.right||e.clientY>r.bottom)d.close()}))
function ask(t,body,ok,fn,name){
 $('title').textContent=t;$('ask').textContent=body;$('yes').textContent=ok
 $('rename').hidden=name==null;$('rename').value=name??''
 $('yes').onclick=()=>{let v=$('rename').value.trim();if(name!=null&&!v){$('ask').textContent='名称不能为空';return}close('prompt');fn(v)}
 show('prompt');if(name!=null){$('rename').focus();$('rename').select()}
}
function warn(text){ask('操作提示',text,'知道了',()=>{})}
function get(k,def){try{return JSON.parse(localStorage.getItem(k))??def}catch{return def}}
function put(k,v){try{localStorage.setItem(k,JSON.stringify(v));return true}catch{return false}}
const good=p=>Array.isArray(p)&&p.length===2&&p.every(Number.isFinite)&&Math.abs(p[0])<=90&&Math.abs(p[1])<=180
const valid=pts=>Array.isArray(pts)&&pts.length<=20000&&pts.every(good)
const km=m=>m<1000?Math.round(m)+' m':(m/1000).toFixed(2)+' km'
const presets=[['上海 · 人民广场',31.230416,121.473701],['上海 · 外滩',31.239703,121.4903],['上海 · 陆家嘴',31.2397,121.4998],['北京 · 天安门',39.908722,116.397499],['深圳 · 市民中心',22.543099,114.057869],['杭州 · 西湖',30.246136,120.15513],['浑南校区田径场',41.65210998,123.4137403]]
const names=['跑步','步行','骑行','驾车'],defaults=i=>({mode:i,speed:[10,5.4,20,50][i],cadence:i===1?112:172,drift:6,offset:[1.2,1,1,2][i],fixed:false,jitter:true,loop:false,rounds:0})
function allowed(o){return !!o&&Number.isInteger(o.mode)&&o.mode>=0&&o.mode<4&&Number.isInteger(o.rounds)&&o.rounds>=0&&o.rounds<=999&&['speed','cadence','drift','offset'].every(k=>Number.isFinite(o[k]))&&o.speed>=.1&&o.speed<=300&&o.cadence>=40&&o.cadence<=240&&o.drift>=0&&o.drift<=30&&o.offset>=0&&o.offset<=30&&['loop','fixed','jitter'].every(k=>typeof o[k]==='boolean')}
function cleanOptions(o){
 const value=defaults(o.mode)
 for(const k of Object.keys(value))value[k]=o[k]
 return value
}
let state={},point=[31.230416,121.473701],pointName='上海 · 人民广场',pts=[],modeRoute=false,tool='pan',title='手绘路线',opts=defaults(0),routeId='',dirty=false,follow=get('fl.follow',true)
const draft=get('fl7.draft',null),prev=draft||get('fl3',null)
if(prev&&good(prev.point)&&valid(prev.pts)){
 pts=prev.pts;point=prev.point;title=String(prev.title||title).slice(0,60);modeRoute=!!prev.routeMode;pointName=prev.pointName||'选中位置';routeId=prev.id||'';dirty=!!prev.dirty
 if(allowed(prev.opts))opts=cleanOptions(prev.opts)
 else if(+prev.speed>=.1&&+prev.speed<=300)opts={...defaults(+prev.speed===5.4?1:0),loop:!!prev.loop,speed:+prev.speed}
}
function persist(){
 if(!put('fl7.draft',{point,pointName,pts,title,id:routeId,routeMode:modeRoute,opts,dirty}))local('草稿空间不足，请导出或保存路线')
}
const map=L.map('map',{zoomControl:false,attributionControl:false,preferCanvas:true,worldCopyJump:true,maxZoom:19,minZoom:2}).setView(point,16)
L.control.attribution({prefix:false}).addTo(map)
let source='grid',tiles,drawLayer=L.layerGroup().addTo(map),travel,cursor,track=[],lengths=[],distance=0,historyPts=[],redoPts=[]
rawGaode=!!get('fl.raw',false)
const grid=L.gridLayer({attribution:'WGS-84 · 离线网格'})
grid.createTile=c=>{
 const node=el('canvas');node.width=node.height=256;let ctx=node.getContext('2d')
 ctx.fillStyle='#e8efef';ctx.fillRect(0,0,256,256)
 for(let i=0;i<256;i+=32){ctx.fillStyle=i?'#dbe7e6':'#cddfdf';ctx.fillRect(i,0,1,256);ctx.fillRect(0,i,256,1)}
 let p=map.unproject([256*c.x,256*c.y],c.z).wrap();ctx.fillStyle='#7e9c9c';ctx.font='12px sans-serif';ctx.fillText(p.lat.toFixed(4)+'°  '+p.lng.toFixed(4)+'°',10,18);return node
}
function project(p){return source==='gaode'?wgs2gcj(...p):p.slice()}
function real(ll){let p=ll.wrap();return source==='gaode'?gcj2wgs(p.lat,p.lng):[p.lat,p.lng]}
function mapSource(s,save=true){
 const center=tiles?real(map.getCenter()):point
 if(tiles)tiles.remove()
 source=['gaode','osm','grid'].includes(s)?s:'gaode'
 if(save)put('fl.layer',source)
 let g=source==='gaode',loaded=0,failed=0
 const layer=tiles=source==='grid'?grid:L.tileLayer(g?'https://webrd0{s}.is.autonavi.com/appmaptile?lang=zh_cn&size=1&scale=1&style=8&x={x}&y={y}&z={z}':'https://tile.openstreetmap.org/{z}/{x}/{y}.png',{subdomains:'1234',maxZoom:19,maxNativeZoom:g?18:19,attribution:g?'© 高德地图':'© OpenStreetMap contributors'})
 const fallback=()=>{if(tiles===layer&&!loaded&&failed){mapSource('grid',false);local('在线地图不可用，已切换离线网格。点图层可重试')}}
 if(layer!==grid)layer.on('loading',()=>{failed=loaded=0}).on('tileload',()=>loaded++).on('tileerror',()=>{if(++failed===3)setTimeout(fallback,650)}).on('load',fallback)
 map.setView(project(center),map.getZoom(),{animate:false});layer.addTo(map);redraw()
}
function layers(){
 $('raw').checked=rawGaode;$('baseChoices').replaceChildren()
 for(const [id,label,sub] of [['gaode','高德地图',rawGaode?'强制 WGS-84':'GCJ-02 · 自动转换'],['osm','OpenStreetMap','WGS-84'],['grid','离线网格','不请求地图图块']]){
  row($('baseChoices'),(id===source?'✓  ':'')+label,sub,'layers',()=>{leave();mapSource(id)})
 }
 openOnly('layers')
}
$('layer').onclick=layers
$('raw').onchange=()=>{let p=real(map.getCenter());rawGaode=$('raw').checked;put('fl.raw',rawGaode);map.setView(project(p),map.getZoom(),{animate:false});redraw();layers()}
function focusPoint(p,zoom=map.getZoom()){
 const b=mapWindow(),size=map.getSize()
 const shift=[(size.x-b.left-b.right)/2,(size.y-b.top-b.bottom)/2]
 map.setView(map.unproject(map.project(project(p),zoom).add(shift),zoom),zoom,{animate:false})
}
function fit(){
 const b=mapWindow(),size=map.getSize()
 if(modeRoute&&pts.length>1)map.fitBounds(pts.map(project),{paddingTopLeft:[b.left,b.top],paddingBottomRight:[size.x-b.right,size.y-b.bottom],maxZoom:18,animate:false})
 else focusPoint(modeRoute&&pts.length?pts[0]:point,Math.max(15,map.getZoom()))
}
function remember(){historyPts.push(pts.map(p=>p.slice()));if(historyPts.length>35||historyPts.length*pts.length>100000)historyPts.shift();redoPts=[]}
function change(){dirty=true;redraw();persist()}
function undo(back){
 if(state.playing)return
 let src=back?historyPts:redoPts,dest=back?redoPts:historyPts
 if(src.length){dest.push(pts);pts=src.pop();change()}
}
function pick(p,name='选中位置',move=false){
 if(!good(p)||state.playing)return
 point=p;pointName=name;modeRoute=false;setTool('pan');if(move)focusPoint(p,Math.max(16,map.getZoom()))
}
function setTool(t){
 if(state.playing)t='pan'
 if(t!=='draw'&&stroke){stroke=null;dirty=true}
 tool=t;let free=modeRoute&&tool==='draw'
 map.dragging[free?'disable':'enable']();map.doubleClickZoom[free?'disable':'enable']()
 $('map').classList.toggle('draw',free);redraw();persist()
}
function mark(p,idx){
 let edit=tool==='edit'&&!state.playing,flag=idx===0?'起':idx===pts.length-1?'终':'',size=flag?28:17
 const m=L.marker(p,{interactive:edit,draggable:edit,keyboard:false,icon:L.divIcon({className:'',iconSize:[size,size],html:flag?'<div class="flag '+(idx?'end':'')+'">'+flag+'</div>':'<div class="vertex"></div>'})}).addTo(drawLayer)
 if(edit){
  m.on('dragstart',()=>remember()).on('dragend',()=>{if(!state.playing){let v=real(m.getLatLng());if(good(v))pts[idx]=v;change()}})
  m.on('click',()=>{if(!state.playing){remember();pts.splice(idx,1);change()}})
 }
}
function linePath(){return (opts.loop||state.closing&&state.playing)&&pts.length>1?[...pts,pts[0]]:pts}
function redraw(){
 drawLayer.clearLayers();track=[];lengths=[0];distance=0
 if(modeRoute){
  const list=linePath();track=list.map(project)
  for(let i=1;i<list.length;i++){distance+=hav(...list[i-1],...list[i]);lengths.push(distance)}
  if(track.length>1){
   for(let [color,weight] of [['#fff',8],['#007e70',5]])L.polyline(track,{weight,color,interactive:false,lineCap:'round'}).addTo(drawLayer)
  }
  if(tool==='edit'&&!state.playing){
   let bounds=map.getBounds().pad(.08),lastPoint=null,shown=0
   pts.forEach((p,i)=>{
    let screen=map.latLngToContainerPoint(track[i])
    if(i===0||i===pts.length-1||shown<220&&bounds.contains(track[i])&&(!lastPoint||screen.distanceTo(lastPoint)>22)){mark(track[i],i);shown++;lastPoint=screen}
   })
  }else if(pts.length){if(pts.length>1)mark(track[pts.length-1],pts.length-1);mark(track[0],0)}
 }else{
  const m=L.marker(project(point),{icon:L.divIcon({className:'',iconSize:[32,32],iconAnchor:[16,31],html:'<div class="pin"></div>'}),draggable:true}).addTo(drawLayer)
  m.on('dragend',()=>pick(real(m.getLatLng())))
 }
 refresh()
}
function live(){
 if(travel){travel.remove();travel=null}
 if(modeRoute&&track.length>1&&state.meters>0&&state.total&&state.playing){
  let along=state.meters*distance/state.total,i=1
  while(i<lengths.length-1&&along>lengths[i])i++
  let f=(along-lengths[i-1])/Math.max(.00001,lengths[i]-lengths[i-1]),a=track[i-1],b=track[i]
  travel=L.polyline([...track.slice(0,i),[a[0]+f*(b[0]-a[0]),a[1]+f*(b[1]-a[1])]],{interactive:false,color:'#f48642',weight:5}).addTo(map)
 }
 if(good(state.point)){
  let p=project(state.point)
  if(!cursor)cursor=L.marker(p,{interactive:false,keyboard:false,zIndexOffset:5000,icon:L.divIcon({className:'runner',iconSize:[20,20]})}).addTo(map)
  cursor.setLatLng(p)
 }else if(cursor){cursor.remove();cursor=null}
}
$('center').onclick=()=>state.playing&&good(state.point)?focusPoint(state.point):fit()
$('undo').onclick=()=>undo(true);$('redo').onclick=()=>undo(false)
$('single').onclick=()=>{modeRoute=false;setTool('pan');fit()}
$('multi').onclick=()=>{modeRoute=true;setTool(pts.length?'pan':'draw');if(pts.length)fit()}
all('[data-tool]').forEach(b=>b.onclick=()=>setTool(b.dataset.tool))
map.on('click',e=>{
 if(state.playing)return
 let p=real(e.latlng)
 if(!modeRoute){pick(p);return}
 if(tool!=='edit'||pts.length>=20000||!good(p))return
 let best=Infinity,index=pts.length
 for(let i=1;i<track.length;i++){
  let dist=L.LineUtil.pointToSegmentDistance(e.layerPoint,map.latLngToLayerPoint(track[i-1]),map.latLngToLayerPoint(track[i]))
  if(dist<best){best=dist;index=i}
 }
 remember();pts.splice(index,0,p);change()
})
map.on('moveend',()=>{if(tool==='edit'&&!state.playing)redraw()})
let stroke=null,frameID=0
function drawAt(e,force){
 let xy=map.mouseEventToContainerPoint(e),p=real(map.containerPointToLatLng(xy))
 if(!good(p)||pts.length>=20000||!force&&xy.distanceTo(stroke.xy)<7)return
 if(!pts.length||hav(...pts.at(-1),...p)>=.5){pts.push(p);stroke.xy=xy}
 if(!frameID)frameID=requestAnimationFrame(()=>{frameID=0;redraw()})
}
$('map').addEventListener('pointerdown',e=>{
 if(tool!=='draw'||state.playing||e.button!==0)return
 if(!e.isPrimary){if(stroke){stroke=null;undo(true);redoPts=[];refresh()}return}
 if(pts.length>=20000)return local('已达 20,000 个节点')
 remember();stroke={id:e.pointerId,xy:map.mouseEventToContainerPoint(e)}
 $('map').setPointerCapture(e.pointerId);drawAt(e,true)
})
$('map').addEventListener('pointermove',e=>{if(stroke&&e.pointerId===stroke.id)drawAt(e,false)})
for(let name of ['pointerup','pointercancel','lostpointercapture'])$('map').addEventListener(name,e=>{
 if(stroke&&stroke.id===e.pointerId){stroke=null;change()}
})
