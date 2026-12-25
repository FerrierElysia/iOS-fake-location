'use strict';
const sessionKey=document.querySelector('meta[name=fakeloc-session]').content;
const localFetch=(path,opt={})=>fetch(path,{...opt,headers:{...opt.headers,'X-FakeLoc':sessionKey}});
let remembered={},starting=0,progressBusy=false;
function idleUI(s){
 $('idle').checked=s.auto_idle!==false;
 $('idleHint').textContent=s.auto_idle===false?'保持连接':s.preview?'仅设备会话':'设点、暂停或停止后';
}
$('idle').onchange=task(async()=>{
 const enabled=$('idle').checked;
 try{await command('idle',{enabled});notify(enabled?'已启用设备空闲断连，本地暂停不计时':'已关闭自动断连。结束时请主动恢复定位')}
 finally{idleUI(state)}
});
$('cancelLink').onclick=task(()=>api('cancel'));
setInterval(async()=>{
 if(!running||progressBusy||!starting||Date.now()-starting<480)return;
 const id=seq;progressBusy=true;
 try{
  const s=await fetchData('/api/state',{},3)
  if(!running||seq!==id||!s.busy)return;
  $('stageStatus').hidden=false;
  $('stageStatus').firstElementChild.textContent=(s.stage||'正在处理')+' · '+Math.floor((Date.now()-starting)/1000)+' 秒';
  $('cancelLink').hidden=s.connected||!['select','set','start','resume'].includes(s.busy)
 }catch{}finally{progressBusy=false}
},500);

let state={preview:true},devices=[],library=[],backups=[],mode='running',presets=[],dead=false,epoch=-1,notifyId,errors=0,seq=0,running=false,reading=false,stale=false,loading=false;
const modal=$('modal'),body=$('content'),speedDefaults={running:10,cycling:20,driving:50};
const nice=e=>String(e?.message||e).replace(/^TypeError: /,'');
const active=()=>state.playing||state.paused;
function notify(msg){
 clearTimeout(notifyId);
 const t=$('toast');
 if(modal.open){
  const el=document.createElement('div');el.className='pref warning';el.textContent=msg;
  body.prepend(el);modal.scrollTop=0;return
 }
 t.hidden=false;t.textContent=msg;notifyId=setTimeout(()=>t.hidden=true,4700)
}
async function fetchData(path,opts={},seconds=15){
 const abort=new AbortController(),id=setTimeout(()=>abort.abort(),seconds*1000);
 try{
  const res=await localFetch(path,{...opts,signal:abort.signal});
  const data=await res.json();
  if(!res.ok)throw Error(data.error||'操作未完成');
  return data
 }catch(e){
  if(e.name==='AbortError')throw Error('等待超时，正在核对后台状态');
  if(e instanceof TypeError)throw Error('无法连接本机服务，请检查程序状态');
  throw e
 }finally{clearTimeout(id)}
}
function api(action,obj={}){
 return fetchData('/api/action',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({...obj,action})},action==='inspect_version'?610:175)
}
function task(fn){return async function(...args){try{await fn.apply(this,args)}catch(e){notify(nice(e))}}}
function el(tag,text,cls=''){
 const a=document.createElement(tag);if(text!=null)a.textContent=text;a.className=cls;return a
}
function btn(title,run,cls='bordered'){
 const b=el('button',title,cls);b.type='button';b.onclick=task(async()=>{if(b.disabled)return;b.disabled=true;try{await run()}finally{b.disabled=false}});return b
}
function close(){if(modal.open)modal.close()}
function dialog(title,...items){
 $('heading').textContent=title;body.replaceChildren(...items);if(!modal.open)modal.showModal();
 modal.scrollTop=0;$('toast').hidden=true
}
$('close').onclick=close;
function footer(...buttons){let f=el('div',null,'footer');f.append(...buttons);return f}
function ask(title,description,label,run,warning=false){
 dialog(title,el('p',description),footer(btn('取消',close),btn(label,async()=>{close();await run()},warning?'danger':'primary')))
}
function day(){return new Date().toLocaleString('sv-SE').replaceAll(':','-')}
function download(filename,content,mime='application/json'){
 const href=URL.createObjectURL(new Blob([content],{type:mime})),a=el('a');
 a.href=href;a.download=filename.replace(/[\\/:*?"<>|]/g,'_');document.body.append(a);a.click();a.remove();
 setTimeout(()=>URL.revokeObjectURL(href),60000)
}
function timeFmt(sec){
 return [Math.floor(sec/3600),Math.floor(sec%3600/60),Math.floor(sec%60)].map(x=>String(x).padStart(2,'0')).join(':')
}
function setMode(m){
 mode=m;document.querySelectorAll('[data-mode]').forEach(b=>b.classList.toggle('chosen',b.dataset.mode===m))
}
function speedUI(x){
 $('speed').value=x;$('slider').max=Math.min(500,Math.max(x,{running:30,cycling:60,driving:160}[mode]));$('slider').value=x
}
function toggles(){
 $('jitterRow').hidden=$('fixed').checked;
 if($('fixed').checked)$('jitter').checked=false
}
function syncOptions(s){
 setMode(s.mode||'running');speedUI(s.speed_kmh||10);
 $('loop').checked=s.loop;$('fixed').checked=s.deterministic;$('jitter').checked=s.jitter;toggles();
}
function render(s){
 idleUI(s);
 $('mobile').hidden=!!s.offline;
 $('idle').disabled=running||!!s.busy;
 if(window.chrome?.webview)window.chrome.webview.postMessage(s.preview?'本地演练':s.recovery?'待核对':s.playing?'设备播放中':s.connected?'设备会话中':'设备待命');
 const ready=!s.preview&&s.connected;
 $('deviceText').textContent=dead?'服务失联':s.preview?'本地演练':(s.device||'USB 设备')+(s.missing?' · 已断开':s.recovery?' · 待核对':ready?' · 已连接':' · 待命');
 $('device').className=(s.missing||s.recovery||dead)?'lost':ready?'live':'';
 $('recoverText').textContent=s.preview?'结束演练':'恢复真实定位';
 $('safety').textContent=s.preview?'本地演练只在此窗口中运行，不会改变手机位置。':'设点和播放会影响所选手机。停止播放后请点击恢复真实定位。';
 let warn=dead?'控制台失联，设备状态未知。请检查桌面程序，正在自动重连。':s.recovery||s.error||(s.missing?'设备已断开，请重连后核对。':s.pending_single?'正在完成返程，随后切换单次。':'');
 if(!warn&&!s.preview&&s.device_id!==approvedTarget)warn='目标由其他窗口选定。执行定位操作前，请核对设备。';
 $('alert').hidden=!warn;$('alert').textContent=warn;
 $('phase').textContent=dead?'状态未知':s.busy?'正在处理…':s.playing?'播放中 · '+(s.loop?'循环':'单次'):s.sleeping?'已断连 · 进度已保留':s.paused?'已暂停':s.finished?'已完成':s.route?'已停止':s.lat!=null?'已设点':'准备就绪';
 if(!s.preview&&s.idle_seconds!=null&&!s.playing)$('phase').textContent+=' · '+s.idle_seconds+' 秒后尝试恢复';
 $('timer').textContent=timeFmt(s.elapsed_s||0);
 $('mileage').textContent=((s.distance_m||0)/1000).toFixed(2);
 $('laps').textContent=s.laps||0;
 $('liveSpeed').textContent=(s.playing?s.motion?.speed_kmh||0:0).toFixed(1);
 $('progress').style.width=((s.progress||0)*100)+'%';
 $('pace').hidden=!(s.playing&&s.mode==='running'&&!s.deterministic);
 if(!$('pace').hidden)$('pace').textContent='配速 '+timeFmt(Math.round((s.motion?.pace||0)*60)).slice(3)+' / km · 步频 '+(s.motion?.cadence||0);
 const label=s.playing?'暂停':s.paused?'继续':s.preview?'开始演练':'开始播放';
 if($('play').textContent!==label)$('play').innerHTML=icon(s.playing?'pause':'play')+label;
 $('play').disabled=!!(dead||running||s.busy||s.missing||s.recovery);
 $('recover').disabled=dead||running||!!s.busy;
 $('stop').disabled=!active()||dead||running;
 $('reset').disabled=!pts.length||running||dead;
 paint(dead?{lat:null,lng:null}:s);
}
let approvedTarget='preview',targetGeneration=0;
async function command(op,data={}){
 if(running)throw Error('上一个操作尚未完成，请稍候');
 if(!state.preview&&approvedTarget!==state.device_id&&['start','resume','set','reset','speed','mode','loop','options'].includes(op)){
  const target=state.device_id;
  ask('确认当前设备','此窗口的目标已变为 '+(state.device||'USB 设备')+'。请确认设备后重新操作。','确认设备',()=>{
   if(state.device_id!==target)throw Error('目标已改变，请重新核对设备');
   approvedTarget=target;render(state);notify('设备已确认，请重新执行操作')
  });
  throw Error('为避免误操作，本次指令未发送。')
 }
 if(state.sleeping&&['resume','reset'].includes(op)&&!data.confirm){
   const currentTarget=state.device_id
   ask('重新连接并继续？','目标为 '+state.device+'。设备将重新设点，请先核对目标和恢复状态。','确认并继续',()=>{
    if(state.device_id!==currentTarget)throw Error('设备已变化，请重新核对')
    return command(op,{...data,confirm:true})
   })
   return state
 }
 starting=Date.now();running=true;let id=++seq;render({...state,busy:op});
 try{
  let s=await api(op,{...data,target:state.device_id||'preview'});
  if(id===seq){
   if(op==='select'){approvedTarget=s.device_id||'preview';targetGeneration++;$('hits').hidden=true}
   state=s;epoch=s.draft_epoch;dead=false;sentRevision=s.revision;
   if(s.notice&&['stop','clear','select'].includes(op))notify(s.notice)
  }
  return s
 }finally{running=false;starting=0;$('stageStatus').hidden=true;render(state)}
}
async function poll(full=false){
 if(reading||running)return;
 reading=true;
 const id=seq;
 try{
  let s=await fetchData('/api/state'+(full?'?full=1':''),{},2.5);
  if(!full&&(dead||s.draft_epoch!==epoch||!presets.length))s=await fetchData('/api/state?full=1',{},3);
  if(running||seq!==id)return;
  dead=false;errors=0;
  if(s.presets)presets=s.presets;
   if(s.speeds)remembered=s.speeds;
  if(s.notice&&s.notice!==state.notice&&s.notice.includes('空闲'))notify(s.notice);
  const external=s.draft_epoch!==epoch;
  const targetChanged=(s.device_id||'preview')!==(state.device_id||'preview');
  state=s;epoch=s.draft_epoch;
  if(targetChanged){
   targetGeneration++;approvedTarget='preview';close();$('hits').hidden=true;
   drawing=false;useTool('pan');
   notify(s.preview?'另一个窗口已切换为本地演练':'目标已切换为 '+s.device+'，操作前请核对设备')
  }
  if(s.points?.length&&s.route&&external){
   if(dirty&&pts.length){cacheDraft();notify('播放路线已切换。停止后可在路线库中找回本窗口草稿。')}
   pts=s.points;current={name:s.route};dirty=false;stale=false;historyPts=[];syncOptions(s);useTool('pan');fit()
  }else if(active()&&s.route&&document.activeElement!==$('speed')&&s.revision!==lastRevision&&s.revision!==sentRevision){
   syncOptions(s);draw()
  }
  lastRevision=s.revision;
  render(s)
 }catch(e){if(++errors>=3){dead=true;render(state)}}finally{reading=false}
}
let lastRevision=-1,sentRevision=-1;
function numeric(v){
 const s=String(v).trim();
 if(!/^[+-]?(?:\d+\.?\d*|\.\d+)$/.test(s)||!Number.isFinite(Number(s)))throw Error('请输入完整有效的数字');
 return Number(s)
}
function options(){
 const v=numeric($('speed').value);
 if(v<.1||v>500)throw Error('速度范围为 0.1 到 500 km/h');
 return {speed_kmh:v,mode,loop:$('loop').checked,deterministic:$('fixed').checked,jitter:$('jitter').checked}
}
$('play').onclick=task(async()=>{
 if(active())return command(state.playing?'pause':'resume');
 if(pts.length<2)throw Error('请先画出至少两个不同的点，或从路线库载入');
 useTool('pan');
 await command('start',{points:pts,label:current?.name||'手绘路线',...options()});
 stale=false;paint(state);fit()
});
$('stop').onclick=task(()=>command('stop'));
$('recover').onclick=task(async()=>{await command('clear');useTool('pan')});
$('reset').onclick=task(async()=>{
 if(state.route&&!stale)await command('reset');
 else if(pts.length)await setPoint(pts[0]);
 fit()
});
function settingsAction(op,data){
 if(!active())return Promise.resolve();
 return command(op,data).catch(e=>{syncOptions(state);draw();throw e})
}
document.querySelectorAll('[data-mode]').forEach(b=>b.onclick=task(async()=>{
 setMode(b.dataset.mode);const speed_kmh=remembered[mode]||speedDefaults[mode];speedUI(speed_kmh);await settingsAction('mode',{mode,speed_kmh})
}));
$('speed').onchange=task(async()=>{
 let v;
 try{v=options().speed_kmh}catch(e){speedUI(state.speed_kmh||speedDefaults[mode]);throw e}
 speedUI(v);await settingsAction('speed',{speed_kmh:v});remembered[mode]=v;await api("remember",{mode,speed_kmh:v})
});
$('slider').oninput=()=>$('speed').value=$('slider').value;
$('slider').onchange=()=>$('speed').onchange();
$('loop').onchange=task(async()=>{draw();await settingsAction('loop',{loop:$('loop').checked});if(dirty)cacheDraft()});
$('fixed').onchange=$('jitter').onchange=task(async()=>{toggles();await settingsAction('options',{deterministic:$('fixed').checked,jitter:$('jitter').checked})});
const setPoint=task(async function(p){
 let lat=numeric(p[0]),lng=numeric(p[1]);
 if(Math.abs(lat)>90||Math.abs(lng)>180)throw Error('纬度应在 -90 到 90 之间，经度应在 -180 到 180 之间');
 const go=async()=>{
  await command('set',{lat,lng});$('lat').value=lat.toFixed(6);$('lng').value=lng.toFixed(6);
  map.setView(project([lat,lng]),Math.max(15,map.getZoom()),{animate:false});notify(state.preview?'已在演练中设点':'已提交位置指令')
 };
 if(active())ask('结束当前播放？','设点会停止路线播放。','设为此位置',go);
 else await go()
});
$('coords').onsubmit=e=>{e.preventDefault();setPoint([$('lat').value,$('lng').value])};
function places(items){
 const rows=items.map(p=>btn(p.name,()=>{close();return setPoint([p.lat,p.lng])},'item'));
 dialog('常用地点',el('p',state.preview?'选择地点后会在演练中设点。':'选择地点将更改当前手机的位置。'),...rows)
}
$('presets').onclick=()=>places(presets);
$('layers').onclick=()=>{
 const buttons=[['grid','坐标网格 · 离线'],['gaode','高德地图 · GCJ-02'],['osm','OpenStreetMap · WGS-84']].filter(([k])=>!state.offline||k==='grid').map(([k,name])=>btn(name,()=>{close();mapSource(k)},source===k?'primary':'bordered'));
 dialog('底图',el('p','在线底图会请求可见范围的地图瓦片。高德默认按区域近似判断坐标转换，边界处可手动校正。'),footer(...buttons),
 btn(rawGaode?'高德坐标 · 强制 WGS-84':'高德坐标 · 自动判断',()=>{const center=real(map.getCenter());rawGaode=!rawGaode;map.setView(project(center),map.getZoom());draw();close();notify(rawGaode?'高德已关闭坐标转换':'高德已恢复自动转换')},'bordered'))
};
$('searchForm').onsubmit=task(async e=>{
 e.preventDefault();const q=$('query').value.trim();if(!q)return $('presets').click();
 if(q.includes(',')||q.includes('，')){
  const parts=q.split(/[,，]/);if(parts.length===2)return setPoint(parts)
 }
 if(state.offline)throw Error('离线模式请使用坐标或常用地点');
 const generation=targetGeneration;
 const send=async()=>{
  $('hits').hidden=false;$('hits').textContent='正在查询…';
  try{
   const result=await fetchData('/api/search?q='+encodeURIComponent(q));
   if(generation!==targetGeneration)return;
   if(!result.length){$('hits').textContent='没有匹配的地点';return}
   $('hits').replaceChildren(...result.map(p=>btn(p.name,()=>{$('hits').hidden=true;return setPoint([p.lat,p.lng])},'')))
  }catch(e){$('hits').textContent='查询失败，请检查网络或直接输入坐标。'}
 };
 if(!searchAllowed)ask('使用在线搜索？','搜索词将发送至 Photon 地点服务。本次窗口内无需重复确认。','允许搜索',async()=>{searchAllowed=true;await send()});
 else await send()
});
let searchAllowed=false;
document.addEventListener('pointerdown',e=>{if(!$('searchForm').contains(e.target))$('hits').hidden=true});
function dirtyGuard(fn){
 if(!canEdit())return;
 if(dirty||storedDraft()?.points?.length)ask('放弃未保存的编辑？','当前画布和本窗口草稿会被替换。已保存的文件保持不变。','继续',async()=>{await fn();forgetDraft()},true);
 else return fn()
}
function setDraft(route){
 current=route||null;pts=(route?.points||[]).map(p=>Array.isArray(p)?p:[p.lat,p.lng]);dirty=false;stale=true;historyPts=[];
 $('loop').checked=!!route?.loop;useTool(route?'pan':'draw');draw();fit()
}
$('newRoute').onclick=()=>dirtyGuard(()=>setDraft(null));
async function refresh(){
 const data=await api('list');
 library=data.routes;backups=data.history
}
function saveDialog(rename=null){
 if(!rename&&pts.length<2)return notify('至少需要两个点');
 let input=el('input');input.placeholder='请输入路线名称';input.maxLength=80;
 input.value=rename?.name||(current?.id&&!current.readonly?current.name:'我的路线 '+day());
 async function save(overwrite){
  const name=input.value.trim();
  if(!name)throw Error('名称不能为空');
  if(rename){
   const r=await api('rename',{id:rename.id,new_name:name});
   if(current?.id===rename.id){current=r;draw()}
   return showLibrary()
  }
  const run=async()=>{
   const r=await api('save',{name,points:pts,loop:$('loop').checked,overwrite_id:overwrite?current.id:null});
   current=r;if(dirty)forgetDraft();dirty=false;draw();close();notify('已保存 '+r.name);await refresh()
  };
  if(overwrite){
   if(name!==current.name)throw Error('覆盖时名称须与原路线相同。新名称请选另存。');
   ask('覆盖已有路线？',current.name+' · '+current.count+' 个点 · '+current.updated?.slice(0,16).replace('T',' ')+'。原文件会先保存到历史记录。','备份后覆盖',run,true);
  }else await run()
 }
 const overwrite=!rename&&current?.id&&!current.readonly;
 const buttons=[btn('取消',close)];
 if(overwrite)buttons.push(btn('覆盖原路线',()=>save(true),'danger'));
 buttons.push(btn(rename?'确定改名':overwrite?'另存为':'保存',()=>save(false),'primary'));
 dialog(rename?'重命名路线':'保存路线',el('p','保留原文件时请使用新名称。同名路线不会被自动覆盖。'),input,footer(...buttons));
 input.focus();input.select();input.onkeydown=e=>{if(e.key==='Enter')buttons.at(-1).click()}
}
$('save').onclick=()=>saveDialog();
async function exportRoute(r,fmt){
 const text=(await api('export',{id:r.id,format:fmt})).text;
 download(r.name+'.'+fmt,text,fmt==='gpx'?'application/gpx+xml':'application/json')
}
$('export').onclick=()=>{
 const name=current?.name||'手绘路线';
 const send=async fmt=>{
  if(!dirty&&current?.id&&current.loop===$('loop').checked)await exportRoute(current,fmt);
  else{
   const info={name,loop:$('loop').checked,points:pts.map(([lat,lng])=>({lat,lng}))};
   const esc=name.replaceAll('&','&amp;').replaceAll('<','&lt;').replaceAll('>','&gt;');
   const text=fmt==='json'?JSON.stringify(info,null,2):'<?xml version="1.0" encoding="UTF-8"?><gpx version="1.1" creator="FakeLoc" xmlns="http://www.topografix.com/GPX/1/1" xmlns:fl="urn:fakeloc:route:2"><trk><name>'+esc+'</name><extensions><fl:loop>'+info.loop+'</fl:loop></extensions><trkseg>'+pts.map(([a,b])=>'<trkpt lat="'+a+'" lon="'+b+'"/>').join('')+'</trkseg></trk></gpx>';
   download(name+'.'+fmt,text,fmt==='json'?'application/json':'application/gpx+xml')
  }
  close()
 };
 dialog('导出当前路线',el('p',name+' · 文件将包含所有精确经纬度。'),footer(btn('GPX',()=>send('gpx')),btn('JSON',()=>send('json'),'primary')))
};
async function backupLibrary(){
 const res=await localFetch('/api/backup',{method:'POST',headers:{'Content-Type':'application/json'},body:'{}'});
 if(!res.ok)throw Error((await res.json()).error||'备份失败');
 download('FakeLoc 路线备份 '+day()+'.zip',await res.blob(),'application/zip')
}
async function showLibrary(archived=false){
 await refresh();
 const group=el('div');
 const cached=storedDraft();
 if(cached?.points?.length&&!archived&&!dirty)group.append(btn('找回本窗口草稿 · '+cached.name,()=>reopenDraft(cached),'primary'));
 for(const r of archived?backups:library){
  const item=el('div',null,'item'),tools=el('div',null,'row');
  const type=r.builtin?'内置 · ':r.legacy?'旧版 · ':'';
  item.append(el('b',r.name),el('div',archived?(r.reason+' · '+r.time.slice(0,19).replace('T',' ')):(type+r.format.toUpperCase()+' · '+r.count+' 点 · '+(r.loop?'循环':'单次')),'sub'));
  if(r.error)item.append(el('p',r.error,'warning'));
  else if(archived)tools.append(btn('还原为新副本',async()=>{const copy=await api('restore',{id:r.id});await showLibrary();body.prepend(el('div','已还原 '+copy.name,'pref'))},'primary'));
  else{
   tools.append(btn('载入',()=>{close();return dirtyGuard(async()=>{const data=await api('route',{id:r.id});setDraft(data);notify('已载入 '+data.name)})},'primary'));
   if(!r.readonly)tools.append(btn('改名',()=>saveDialog(r)));
   tools.append(btn('GPX',()=>exportRoute(r,'gpx')),btn('JSON',()=>exportRoute(r,'json')));
   if(!r.readonly)tools.append(btn('删除',()=>ask('将路线移入历史记录？',r.name+' 可以从历史记录还原。','删除',async()=>{
    await api('delete',{id:r.id});if(current?.id===r.id){current=null;dirty=true;draw()}await showLibrary()
   },true),'danger'))
  }
  item.append(tools);group.append(item)
 }
 dialog(archived?'备份与历史':'路线库',el('p',archived?'删除、改名和覆盖前的原始文件都保留在本机。还原会创建新副本。':'支持 JSON、GPX 与 KML。内置路线可以编辑后另存。'),
 footer(btn(archived?'全部路线':'历史记录 ('+backups.length+')',()=>showLibrary(!archived)),
 btn('备份 ZIP',()=>ask('备份当前个人路线？','导出本机个人路线及旧目录路线的原文件，包含精确位置。内置样例和历史版本不在其中。解压后可逐条导入。','导出备份',backupLibrary)),
 btn('导入文件',()=>{close();$('import').click()},'primary')),group);
 if(!group.childElementCount)group.append(el('div','这里还没有记录。','pref'))
}
$('library').onclick=task(()=>showLibrary());
$('import').onclick=()=>{if(canEdit())$('file').click()};
$('file').onchange=task(async()=>{
 const file=$('file').files[0];$('file').value='';if(!file)return;
 if(file.size>8*1024*1024)throw Error('文件不能超过 8 MiB');
 const text=new TextDecoder('utf-8',{fatal:true,ignoreBOM:true}).decode(await file.arrayBuffer());
 await dirtyGuard(async()=>{
  if(file.name.toLowerCase().endsWith('.json')){
   const data=JSON.parse(text.replace(/^\uFEFF/,''));
   if(data.session&&data.events){
    const s=data.session;
    if(!Array.isArray(s.points)||s.points.length<2)throw Error('此记录没有路线坐标，请选择导出时含坐标的会话');
    if(s.points.length>20000||s.points.some(p=>!Array.isArray(p)||p.length!==2||!p.every(Number.isFinite)||Math.abs(p[0])>90||Math.abs(p[1])>180))throw Error('会话坐标无效');
    if(!['running','cycling','driving'].includes(s.mode)||!(s.speed_kmh>=.1&&s.speed_kmh<=500))throw Error('会话参数无效');
    setDraft(s);syncOptions(s);dirty=true;draw();return notify('已还原初始路线和速度设置，请确认后开始')
   }
  }
  const r=await api('import',{filename:file.name,text});setDraft(r);await refresh();notify('已导入 '+r.name)
 })
});

