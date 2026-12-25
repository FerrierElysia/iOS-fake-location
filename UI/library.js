'use strict'
let favorites=get('fl.favorites',[]),libraryTab='mine',resultsRequest,searchConsent=false
const fmt=p=>p.map(n=>n.toFixed(6)).join(', '),keyId=()=>Date.now().toString(36)+'-'+Math.random().toString(36).slice(2)
function dist(list,loop){
 let len=0
 for(let i=1;i<list.length;i++)len+=hav(...list[i-1],...list[i])
 if(loop&&list.length>1)len+=hav(...list[0],...list.at(-1))
 return len
}
function favoriteIndex(){return favorites.findIndex(a=>hav(...a.slice(1),...point)<.5)}
$('favorite').onclick=()=>{
 let i=favoriteIndex()
 const write=arr=>{if(!put('fl.favorites',arr))return warn('空间不足，收藏未更新');favorites=arr;refresh()}
 if(i>=0)return ask('取消收藏',favorites[i][0],'移除',()=>write(favorites.filter((_,j)=>j!==i)))
 ask('收藏地点',fmt(point),'保存',v=>write([[v,...point],...favorites]),pointName)
}
function coords(){
 $('lat').value=point[0].toFixed(7);$('lng').value=point[1].toFixed(7);openOnly('coord')
}
$('coordinates').onclick=coords
$('useCenter').onclick=()=>{let p=real(map.getCenter());$('lat').value=p[0].toFixed(7);$('lng').value=p[1].toFixed(7)}
$('locate').onclick=()=>{
 let fields=[$('lat').value.trim(),$('lng').value.trim()],p=fields.map(Number)
 if(fields.includes('')||!good(p))return warn('请输入有效纬度和经度')
 leave();pick(p,'坐标设点',true)
}
function placeList(items){
 let box=$('hits');box.replaceChildren()
 for(const [name,lat,lng,sub] of items){
  let p=[lat,lng];if(!good(p))continue
  const add=()=>{if(state.playing||pts.length>=20000)return warn('当前无法追加节点');leave();remember();pts.push(p);modeRoute=true;dirty=true;setTool('pan');focusPoint(p)}
  row(box,name,sub||fmt(p),'pin',()=>{leave();pick(p,name,true)},modeRoute?[['加入',add]]:[])
 }
}
function searchPanel(){
 openOnly('places');$('query').value='';$('resultInfo').textContent='收藏与常用地点 · 在线搜索使用 Photon'
 placeList([...favorites,...presets]);$('query').focus()
}
$('search').onclick=searchPanel
$('places').addEventListener('close',()=>resultsRequest?.abort())
$('query').oninput=()=>{resultsRequest?.abort();let q=$('query').value.trim().toLowerCase()
 $('resultInfo').textContent='本机匹配 · 按搜索键查找更多地点'
 placeList([...favorites,...presets].filter(v=>v[0].toLowerCase().includes(q)))}
async function findPlaces(q){
 resultsRequest?.abort();const req=resultsRequest=new AbortController()
 let id=setTimeout(()=>req.abort(),9000);$('resultInfo').textContent='正在查询 Photon…'
 try{
  let r=await fetch('https://photon.komoot.io/api/?limit=10&q='+encodeURIComponent(q),{signal:req.signal,credentials:'omit',referrerPolicy:'no-referrer'})
  if(!r.ok)throw Error()
  const data=await r.json()
  if(resultsRequest!==req||!$('places').open)return
  const list=data.features.map(f=>{
   const a=f.properties||{},[lng,lat]=f.geometry.coordinates
   return [a.name||a.street||a.city||'匹配地点',lat,lng,[...new Set([a.city,a.district,a.state,a.country].filter(Boolean))].join(' · ')]
  }).filter(v=>good(v.slice(1,3)))
  $('resultInfo').textContent=list.length?'搜索结果 · © OpenStreetMap contributors':'没有找到结果，请试试加上城市名'
  placeList(list)
 }catch{if(req===resultsRequest&&$('places').open&&q===$('query').value.trim())$('resultInfo').textContent='在线搜索不可用，可用收藏、常用地点或直接输入坐标'}
 finally{clearTimeout(id)}
}
$('find').onsubmit=e=>{
 e.preventDefault();const q=$('query').value.trim();if(!q)return
 let pair=q.split(/[\s,，]+/)
 if(pair.length===2&&pair.every(v=>v&&Number.isFinite(+v))){
  if(!good(pair.map(Number)))return warn('坐标超出范围，请按纬度、经度填写')
  leave();pick(pair.map(Number),'坐标搜索',true);return
 }
 if(!searchConsent)return ask('允许本次在线搜索？','搜索词将发送给 Photon 地点服务。不会附加你的路线和当前位置。','允许',()=>{searchConsent=true;findPlaces(q)})
 findPlaces(q)
}
const initialLibrary=()=>({mine:[],trash:[]})
const openDB=new Promise(resolve=>{
 try{
  const req=indexedDB.open('FakeLoc7',1)
  req.onupgradeneeded=()=>req.result.createObjectStore('library')
  req.onsuccess=()=>resolve(req.result);req.onerror=req.onblocked=()=>resolve(null)
 }catch{resolve(null)}
})
let librarySerial=Math.floor(Math.random()*1000000)
const pendingLibrary=new Map()
window.onLibrary=(seq,reply)=>pendingLibrary.get(seq)?.(reply)
function nativeLibrary(write){
 return new Promise((resolve,reject)=>{
  const seq=++librarySerial
  const timer=setTimeout(()=>{pendingLibrary.delete(seq);reject(Error('路线库响应超时，请重新打开查看'))},18000)
  pendingLibrary.set(seq,r=>{
   clearTimeout(timer);pendingLibrary.delete(seq)
   if(!r.ok)return reject(Error('无法读写路线库。请解锁并检查存储空间，路线库上限为 32 MB。'))
   try{
    const v=write||(r.value?JSON.parse(r.value):initialLibrary())
    if(!Array.isArray(v.mine)||!Array.isArray(v.trash))throw Error()
    resolve(v)
   }catch{reject(Error('路线库内容无法识别，已保留原文件'))}
  })
  send('library',write?{seq,payload:JSON.stringify(write)}:{seq})
 })
}
async function database(write){
 if(bridge&&state.libraryV1)return nativeLibrary(write)
 const handle=await openDB
 if(!handle){
  if(write&&!put('fl.library',write))throw Error('保存空间不足')
  return write||get('fl.library',initialLibrary())
 }
 return new Promise((resolve,reject)=>{
  const tx=handle.transaction('library',write?'readwrite':'readonly'),store=tx.objectStore('library')
  let req=write?store.put(write,'routes'):store.get('routes')
  tx.oncomplete=()=>resolve(write||req.result||initialLibrary())
  tx.onabort=tx.onerror=()=>reject(Error('无法访问本机路线库，请先导出路线'))
 })
}
let serial=Promise.resolve()
function updateLibrary(fn,next){
 serial=serial.then(async()=>{
  let lists=await database()
  const result=fn(lists);lists.trash=lists.trash.slice(0,25)
  await database(lists);next(result)
 }).catch(e=>warn(e.message))
}
function guard(fn){if(state.playing)return warn('请先停止播放');if(dirty&&pts.length)ask('替换当前草稿？','未保存的编辑将被替换。','替换',fn);else fn()}
function loadRoute(r){
 guard(()=>{
  leave();modeRoute=true;pts=r.points.map(p=>p.slice());title=r.name;routeId=r.id||'';dirty=!!r.imported
  opts=allowed(r.opts)?cleanOptions(r.opts):{...opts,loop:r.loop===true,rounds:0}
  historyPts=[];redoPts=[];setTool(pts.length?'pan':'draw');fit()
 })
}
function routeValue(name,id){return {id,name,loop:opts.loop,opts:{...opts},points:pts.map(p=>p.slice()),updated:Date.now()}}
function saveAs(copy){
 if(pts.length<2||dist(pts,false)<.5)return warn('请先画出至少两个不同的节点')
 const existing=routeId&&!copy
 ask(existing?'更新路线':'保存为新路线','保存路线、运动参数与循环设置。更新前的版本可在历史中找回。','保存',name=>{
  const record=routeValue(name,existing||keyId())
  updateLibrary(l=>{
   const old=l.mine.find(v=>v.id===record.id);if(old)l.trash.unshift(old)
   l.mine=[record,...l.mine.filter(v=>v.id!==record.id)]
  },()=>{title=name;routeId=record.id;dirty=false;leave();persist();redraw();local('已保存到我的路线')})
 },copy&&routeId?title+' 副本':title)
}
function removeRecord(id){
 ask('移入历史版本？','最近 25 个历史版本可以还原为副本。','移入历史',()=>updateLibrary(l=>{
  let r=l.mine.find(x=>x.id===id);if(!r)throw Error('没有找到这条路线')
  l.trash.unshift(r);l.mine=l.mine.filter(x=>x.id!==id)
 },()=>{if(routeId===id){routeId='';dirty=true;persist()}shelf()}))
}
function renameRecord(r){
 ask('重命名路线','原名称和内容将保留在历史版本中。','确认',name=>updateLibrary(l=>{
  let v=l.mine.find(x=>x.id===r.id);if(!v)throw Error('路线已变化')
  l.trash.unshift({...v});v.name=name;v.updated=Date.now()
 },()=>{if(routeId===r.id){title=name;persist();refresh()}shelf()}),r.name)
}
async function shelf(tab='mine'){
 libraryTab=tab;openOnly('shelf');$('list').replaceChildren()
 for(let id of ['mine','builtins','trash'])$(id).classList.toggle('current',id===tab)
 let lists
 try{lists=await database()}catch(e){return warn(e.message)}
 if(tab!==libraryTab)return
 const rows=tab==='builtins'?examples:lists[tab]
 if(!rows.length)$('list').append(el('p',tab==='trash'?'删除或更新的路线会出现在这里。':'还没有保存路线。可以先试试内置路线，或导入电脑端文件。'))
 for(let r of rows){
  let restore=()=>updateLibrary(l=>l.mine.unshift({...r,id:keyId(),updated:Date.now(),name:(r.name+' 副本').slice(0,60)}),()=>shelf())
  const buttons=tab==='mine'?[['改名',()=>renameRecord(r)],['删除',()=>removeRecord(r.id)]]:tab==='trash'?[['还原',restore]]:[]
  row($('list'),r.name,r.points.length+' 点 · '+km(dist(r.points,r.loop))+(r.loop?' / 圈':'')+(r.updated?' · '+new Date(r.updated).toLocaleDateString():''),'nodes',tab==='trash'?restore:()=>loadRoute(r),buttons)
 }
}
for(let id of ['mine','builtins','trash'])$(id).onclick=()=>shelf(id)
$('openLibrary').onclick=$('library').onclick=()=>shelf()
$('save').onclick=()=>saveAs(false);$('saveAs').onclick=()=>saveAs(true)
function editor(){
 $('routeInfo').textContent=title+' · '+pts.length+' 个节点 · '+km(distance)
 for(const n of ['fresh','openLibrary','reverse','appendCenter','empty','import','demo','rehearse'])$(n).disabled=!!state.playing
 $('rehearse').disabled=!!(state.playing||state.connected||state.uncertain)
 $('restart').disabled=!state.playing
 openOnly('editor')
}
$('edit').onclick=editor
$('fresh').onclick=()=>loadRoute({name:'手绘路线',loop:false,points:[]})
$('empty').onclick=()=>{leave();remember();pts=[];change()}
$('reverse').onclick=()=>{leave();remember();pts.reverse();change()}
$('appendCenter').onclick=()=>{if(pts.length>=20000)return warn('已达节点上限');leave();remember();pts.push(real(map.getCenter()));modeRoute=true;change()}
$('demo').onclick=()=>loadRoute(examples[0])
$('import').onclick=$('importMore').onclick=()=>$('file').click()
function decode(raw,filename){
 let list=[],loop=false,name=filename.replace(/\.[^.]+$/,''),saved
 if(/\.json$/i.test(filename)){
  const data=JSON.parse(raw),v=data.session||data,points=Array.isArray(v)?v:v.points
  list=points.map(p=>Array.isArray(p)?p.slice(0,2):[p.lat,p.lng??p.lon])
  if(v.loop!==undefined&&typeof v.loop!=='boolean')throw Error()
  loop=v.loop===true;name=typeof v.name==='string'?v.name:name
  if(allowed(v.opts))saved={...cleanOptions(v.opts),loop}
  else if(data.session){
   let mode=['running','walking','cycling','driving'].indexOf(v.mode)
   let o={...defaults(mode<0?0:mode),loop,fixed:!!v.deterministic,jitter:v.jitter!==false,speed:v.speed_kmh}
   if(allowed(o))saved=o
  }
 }else{
  if(/<!DOCTYPE|<!ENTITY/i.test(raw))throw Error()
  const doc=new DOMParser().parseFromString(raw,'application/xml')
  if(doc.querySelector('parsererror'))throw Error()
  function num(x){if(!x||!x.trim())throw Error();return Number(x)}
  for(let n of doc.getElementsByTagName('*')){
   if(['rtept','trkpt'].includes(n.localName))list.push([num(n.getAttribute('lat')),num(n.getAttribute('lon'))])
   if(n.localName==='coordinates')for(let part of n.textContent.trim().split(/\s+/)){let [a,b]=part.split(',');list.push([num(b),num(a)])}
   if(n.localName==='coord'){let [a,b]=n.textContent.trim().split(/\s+/);list.push([num(b),num(a)])}
   if(n.localName==='name'&&n.parentNode?.localName==='trk')name=n.textContent
   if(n.localName==='loop')loop=n.textContent.trim()==='true'
   if(list.length>20000)throw Error()
  }
 }
 if(!valid(list)||list.length<2||dist(list,false)<.5)throw Error()
 return {name:name.trim().slice(0,60)||'导入路线',loop,points:list,opts:saved,imported:true}
}
$('file').onchange=async()=>{
 const f=$('file').files[0];$('file').value='';if(!f)return
 try{if(f.size>4194304)throw Error();loadRoute(decode(await f.text(),f.name))}
 catch{warn('请检查 JSON、GPX 或 KML 文件，最大 4 MB、20,000 个有效点。ZIP 请先在文件 App 解压。')}
}
function serialize(r){return JSON.stringify({name:r.name,loop:r.loop,opts:r.opts,points:r.points.map(([lat,lng])=>({lat,lng}))})}
function exportTo(data,kind){
 if(bridge){
  if(kind==='zip'){
   let parts=[];for(let i=0;i<data.length;i+=16384)parts.push(String.fromCharCode(...data.subarray(i,i+16384)))
   data=btoa(parts.join(''))
  }
  send('export',{data,gpx:kind==='gpx',zip:kind==='zip'});return
 }
 const link=el('a');link.download='FakeLoc.'+kind;link.href=URL.createObjectURL(new Blob([data]));link.click();setTimeout(()=>URL.revokeObjectURL(link.href),20000)
}
function exportRoute(gpx){
 if(pts.length<2)return warn('至少需要两个路线节点')
 let xmlName=title.replaceAll('&','&amp;').replaceAll('<','&lt;').replaceAll('>','&gt;')
 let data=gpx?'<?xml version="1.0" encoding="UTF-8"?><gpx version="1.1" creator="FakeLoc" xmlns="http://www.topografix.com/GPX/1/1" xmlns:fl="urn:fakeloc:route:2"><trk><name>'+xmlName+'</name><extensions><fl:loop>'+opts.loop+'</fl:loop></extensions><trkseg>'+pts.map(([a,b])=>'<trkpt lat="'+a.toFixed(12)+'" lon="'+b.toFixed(12)+'"/>').join('')+'</trkseg></trk></gpx>':serialize(routeValue(title,routeId))
 leave();exportTo(data,gpx?'gpx':'json')
}
$('json').onclick=()=>exportRoute(false);$('gpx').onclick=()=>exportRoute(true)
// Uncompressed ZIP with UTF-8 entry names. Always generate a safe, unique leaf name.
function archive(routes){
 const enc=new TextEncoder(),files=[],index=[];let pos=0,dir=0
 if(!routes.length||routes.length>500)throw Error('请选择 1 至 500 条个人路线')
 const bin=(...fields)=>new Uint8Array(fields.flatMap(([v,n])=>Array.from({length:n},(_,i)=>v>>>(i*8)&255)))
 routes.forEach((r,i)=>{
  const name=enc.encode('Route-'+(i+1)+'.json'),data=enc.encode(serialize(r))
  if(pos+data.length>5500000)throw Error('备份超过 5.5 MB，请分别导出路线')
  let crc=-1;for(let b of data){crc^=b;for(let j=0;j<8;j++)crc=crc&1?(crc>>>1)^0xedb88320:crc>>>1}
  let header=bin([20,2],[2048,2],[0,2],[0,2],[33,2],[~crc,4],[data.length,4],[data.length,4],[name.length,2],[0,2])
  files.push(bin([0x04034b50,4]),header,name,data)
  index.push(bin([0x02014b50,4],[20,2]),header,new Uint8Array(10),bin([pos,4]),name)
  pos+=30+name.length+data.length;dir+=46+name.length
 })
 let buffer=new Uint8Array(pos+dir+22),o=0
 for(let a of [...files,...index,bin([0x06054b50,4],[0,4],[routes.length,2],[routes.length,2],[dir,4],[pos,4],[0,2])]){buffer.set(a,o);o+=a.length}
 return buffer
}
$('backup').onclick=()=>ask('备份个人路线','ZIP 内包含精确坐标和运动参数，请妥善保管。','导出',async()=>{
 try{let data=archive((await database()).mine);leave();exportTo(data,'zip')}catch(e){warn(e.message)}
})
