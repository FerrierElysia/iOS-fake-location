'use strict'
const $=id=>document.getElementById(id),msg=t=>$('note').textContent=t;
const map=L.map('map',{zoomControl:false,attributionControl:false}).setView([31.232,121.473],15)
L.control.attribution({prefix:'Leaflet'}).addTo(map)
const grid=L.gridLayer({attribution:'WGS-84'})
grid.createTile=function(c){
 const canvas=document.createElement('canvas');canvas.width=canvas.height=256
 const g=canvas.getContext('2d');g.fillStyle='#cfdeef'
 for(let i=0;i<256;i+=32){g.fillRect(i,0,1,256);g.fillRect(0,i,256,1)}
 const p=map.unproject([c.x*256+128,c.y*256+128],c.z).wrap()
 g.fillStyle='#6180a1';g.fillText(p.lat.toFixed(4)+', '+p.lng.toFixed(4),8,124)
 return canvas
}
grid.addTo(map)
const osm=L.tileLayer('https://tile.openstreetmap.org/{z}/{x}/{y}.png',{attribution:'© OpenStreetMap contributors',maxZoom:19})
let misses=0
osm.on('tileload',()=>misses=0).on('tileerror',()=>{if(map.hasLayer(osm)&&++misses>=5){map.removeLayer(osm);grid.addTo(map);msg('底图不可用，已切回网格')}})
$('layer').onclick=()=>{if(map.hasLayer(osm)){map.removeLayer(osm);grid.addTo(map)}else if(confirm('将向 OpenStreetMap 请求当前视野的地图瓦片，继续吗？')){misses=0;map.removeLayer(grid);osm.addTo(map)}}
const drawing=L.layerGroup().addTo(map),marker=L.circleMarker([0,0],{radius:9,color:'white',fillColor:'#fc5e22',fillOpacity:1})
let pts=[[31.229,121.472],[31.232,121.469],[31.235,121.473],[31.233,121.476],[31.23,121.474]],title='上海 · 示例路线',past=[],segments=[],total=0,meters=0,secs=0,laps=0,playing=false,last=0,along=0,finished=false
function remember(){
 if(past.length>=12)past.shift()
 past.push([title,pts.map(x=>x.slice())])
}
function valid(points){
 if(!Array.isArray(points)||points.length>20000||points.some(p=>!Array.isArray(p)||p.length!==2||!p.every(Number.isFinite)||Math.abs(p[0])>90||Math.abs(p[1])>180))throw Error("经纬度有误或超过 20,000 个点")
 return points
}
function draw(){
 drawing.clearLayers()
 const arr=pts.slice()
 if($('loop').checked&&arr.length>1)arr.push(arr[0])
 total=0;segments=[]
 for(let i=1;i<arr.length;i++){
  const d=map.distance(arr[i-1],arr[i])
  if(!d)continue
  segments.push([total,d,arr[i-1],arr[i]]);total+=d
 }
 if(pts.length>1){
  L.polyline(pts,{weight:5,color:'#235be1',interactive:false}).addTo(drawing)
  if($('loop').checked)L.polyline([pts[pts.length-1],pts[0]],{dashArray:'7 7',interactive:false}).addTo(drawing)
 }
 pts.forEach((p,i)=>{
  if(pts.length>150&&i&&i!==pts.length-1)return
  const pin=L.marker(p,{icon:L.divIcon({className:'pt '+(!i?'first':i===pts.length-1?'last':''),iconSize:[18,18]}),draggable:!playing&&!secs})
  pin.on('dragend',()=>{remember();const q=pin.getLatLng().wrap();pts[i]=[q.lat,q.lng];draw()})
  pin.on('click',()=>{if(editable()&&confirm('删除此节点？')){remember();pts.splice(i,1);draw()}})
  pin.addTo(drawing)
 })
 $('name').textContent=title;$('distance').textContent=pts.length+' 点 · '+(total/1000).toFixed(2)+' km'
 try{localStorage.setItem('fl21.route',JSON.stringify({title,pts,loop:$('loop').checked}))}catch{msg('未能保存草稿，请导出路线')}
 stats()
}
function fit(){if(pts.length>1)map.fitBounds(pts,{padding:[54,55],maxZoom:17,animate:false});else if(pts.length)map.panTo(pts[0])}
function editable(){if(playing||secs){msg('先回到起点再编辑');return false}return true}
function stats(){
 $('progress').value=total?along/total:0
 $('meter').textContent=meters.toFixed(1)+' m'
 $('time').textContent=[Math.floor(secs/60),Math.floor(secs%60)].map(x=>String(x).padStart(2,'0')).join(':')+' · '+laps+' 圈'
 $('play').textContent=playing?'暂停':finished?'重新演练':secs?'继续':'开始演练'
 $('loop').disabled=!!(playing||secs)
 $('undo').disabled=!past.length
}
function reset(){
 playing=finished=false;along=meters=secs=laps=0;marker.remove();draw();msg('轻触地图追加节点，拖动节点可微调')
}
function tick(){
 if(!playing)return
 const now=performance.now(),dt=Math.min(.5,(now-last)/1000)
 last=now
 const speed=Number($('speed').value)
 if(!(speed>=.1&&speed<=500)){playing=false;msg('请输入 0.1 至 500 km/h 的速度');stats();return}
 const step=$('loop').checked?dt*speed/3.6:Math.min(total-along,dt*speed/3.6)
 meters+=step;secs+=step*3.6/speed;along+=step
 if(along>=total){
  if($('loop').checked){laps+=Math.floor(along/total);along%=total}
  else{along=total;finished=true;playing=false;msg('演练完成')}
 }
 const [start,len,a,b]=segments.find(s=>s[0]+s[1]>=along)||segments[segments.length-1],frac=Math.min(1,(along-start)/len)
 marker.setLatLng([a[0]+frac*(b[0]-a[0]),a[1]+frac*(((b[1]-a[1])+540)%360-180)]).addTo(map)
 stats()
}
setInterval(tick,100)
$('play').onclick=()=>{
 if(total<.001)return msg('请添加两个不同的点')
 if(finished)reset()
 playing=!playing;last=performance.now();msg(playing?'手机本地演练中':'已暂停，进度保留');draw();tick()
}
document.addEventListener('visibilitychange',()=>{if(document.hidden&&playing){playing=false;stats();msg('页面已切至后台，自动暂停')}})
$('reset').onclick=reset;$('center').onclick=fit;$('loop').onchange=draw
map.on('click',e=>{if(!editable()||pts.length>=20000)return;remember();const q=e.latlng.wrap();pts.push([q.lat,q.lng]);draw()})
$('fresh').onclick=()=>{if(!editable())return;remember();pts=[];title='手机路线';draw()}
$('undo').onclick=()=>{if(!editable()||!past.length)return;[title,pts]=past.pop();draw();fit()}
$('import').onclick=()=>{if(editable())$('file').click()}
$('file').onchange=async()=>{
 const f=$('file').files[0];$('file').value='';if(!f)return
 try{
  if(f.size>8388608)throw Error('请选用 8 MiB 以内的路线文件')
  const raw=await f.text()
  let list=[],loop=false
  if(/\.json$/i.test(f.name)){
   const d=JSON.parse(raw),p=d.session||d;list=p.points.map(v=>Array.isArray(v)?v:[v.lat,v.lng]);loop=p.loop===true
  }else{
   if(/<!DOCTYPE/i.test(raw))throw Error('不支持此 XML 格式')
   const x=new DOMParser().parseFromString(raw,'application/xml')
   if(x.querySelector('parsererror'))throw Error('文件格式无效')
   for(const node of x.getElementsByTagName('*')){
    if(['trkpt','rtept'].includes(node.localName)&&node.hasAttribute('lat')&&node.hasAttribute('lon'))list.push([+node.getAttribute('lat'),+node.getAttribute('lon')])
    if(node.localName==='coordinates')for(const row of node.textContent.trim().split(/\s+/)){
     const [a,b]=row.split(',');list.push([+b,+a])
    }
    if(node.localName==='coord'){const [a,b]=node.textContent.trim().split(/\s+/);list.push([+b,+a])}
    if(node.localName==='loop')loop=node.textContent==='true'
   }
  }
  if(valid(list).length<2)throw Error('找不到可用轨迹')
  if(!editable())return
  remember();pts=list;title=f.name.replace(/\.[^.]+$/,'');$('loop').checked=loop;draw();fit();msg('路线已载入')
 }catch(e){msg('无法导入，请检查坐标和文件格式')}
}
$('export').onclick=()=>{
 if(total<.001)return msg('请先绘制路线')
 const data={name:title,loop:$('loop').checked,points:pts.map(([lat,lng])=>({lat,lng}))}
 const a=document.createElement('a')
 a.href=URL.createObjectURL(new Blob([JSON.stringify(data)],{type:'application/json'}));a.download=title+'.json';a.click();setTimeout(()=>URL.revokeObjectURL(a.href),30000)
}
$('help').onclick=()=>alert('轻触地图加点，拖动节点调整，轻点节点删除。支持导入 JSON、GPX 与 KML，导出 JSON 后可在电脑打开。当前网页仅在本机演练，切至后台会暂停。临时分享关闭后请在刷新前导出。通过可信 HTTPS 部署后，可用 Safari 的“添加到主屏幕”保存网页 App。')
try{const saved=JSON.parse(localStorage.getItem('fl21.route'));if(saved){pts=valid(saved.pts);title=saved.title;$('loop').checked=saved.loop}}catch{}
draw();fit()
if(window.isSecureContext&&'serviceWorker' in navigator)navigator.serviceWorker.register('./sw.js').catch(()=>msg('离线安装不可用，请在刷新前导出'))

