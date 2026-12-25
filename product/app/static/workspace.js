'use strict';
async function diagnostics(op='diagnostics',key,wireless=false){
 dialog('设备与诊断',el('div',op==='pair'?'请解锁手机，确认信任…':wireless?'正在检查 Wi-Fi 目标…':'正在检查系统与 Apple 服务…','pref'));
 const data=await api(op,{id:key,wireless});
 if(!modal.open)return;
 devices=data.devices;
 const tabs=footer(btn('USB 连接',()=>diagnostics(),wireless?'bordered':'primary'),btn('Wi-Fi 连接',()=>diagnostics('diagnostics',null,true),wireless?'primary':'bordered'));
 const nodes=[tabs,el('p',wireless?'连接同一可信网络。请先通过 USB 信任本机并开启 Wi-Fi 同步，也可为 iOS 17+ 建立无线配对。':'启动时只在本地演练。选择设备后，设点和播放将改变它的定位。'),el('div',data.message,'pref')];
 if(!state.preview)nodes.push(btn('结束设备会话并进入演练',async()=>{close();await command('select',{id:'preview'});useTool('pan')},'primary'));
 for(const d of devices){
  const item=el('div',null,'item'),row=el('div',null,'row');
  const how={USB:'USB',Network:'Wi-Fi 同步',Remote:'Wi-Fi 配对'}[d.transport]
  item.append(el('b',d.name+' · iOS '+(d.version||'未知')),el('div',how+' · '+d.model+' · '+d.id.slice(-5)+' · '+(d.paired?'已配对':'未配对')+' · '+(parseInt(d.version)<16?'经典通道':d.developer===true?'开发者模式已开启':d.developer===false?'开发者模式已关闭':'开发者状态待核对'),'sub'),el('div',d.message,'sub'));
  if(d.ready&&state.device_id!==d.id)row.append(btn('选择此设备',()=>ask('切换至 '+d.name+'？',how+' · 接下来的设点、重置和播放将影响手机上的其他 App。当前播放会停止。','使用此设备',async()=>{await command('select',{id:d.id,wireless});useTool('pan')}),'primary'));
  if(state.preview&&!wireless){
   if(!d.paired)row.append(btn('配对',()=>diagnostics('pair',d.id)));
   if(d.developer===false)row.append(btn('显示开发者模式开关',()=>diagnostics('reveal',d.id)));
   if(typeof d.wifi==='boolean')row.append(btn(d.wifi?'关闭 Wi-Fi 同步':'开启 Wi-Fi 同步',()=>ask('修改手机的 Wi-Fi 同步设置？','此设置将保留在手机上，可通过 USB 返回此处关闭。请只在可信网络中使用。','确认',()=>diagnostics(d.wifi?'wifi_off':'wifi_on',d.id)),'bordered'));
   if(d.developer&&parseInt(d.version)>=17)row.append(btn('配置无线配对',()=>ask('为本机建立无线配对？','将在当前 Windows 用户目录保存与这台手机的配对记录。完成后切换到 Wi-Fi 连接。','配置配对',()=>diagnostics('remote_pair',d.id)),'bordered'));
   if(d.provisioned)item.append(el('div','已配置，切换到 Wi-Fi 连接即可使用','pref'))
  }
  if(d.transport==='Remote'&&state.preview){
   row.append(btn('检查在线状态',async()=>{
    const check=await api('check_remote',{id:d.id})
    item.querySelectorAll('.sub')[1].textContent=check.online?'已确认无线在线 · 可以选择设备':'未发现该设备，请解锁并检查是否在同一网络'
   },'bordered'))
   row.append(btn('移除本地配对',()=>ask('移除此无线配对？','将删除本机保存的无线配对文件。之后需要再次连接 USB 配置。','移除',async()=>{await api('forget_remote',{id:d.id});await diagnostics('diagnostics',null,true)},true),'danger'))
  }
  if(d.ready&&state.device_id===d.id)row.append(el('strong','当前设备'));
  item.append(row);nodes.push(item)
 }
 if(data.os)nodes.push(el('h2','运行环境'),el('div',data.windows+'\nApple 服务 · '+(data.driver===null?'未检查':data.driver?'响应正常':'不可用')+'\n'+data.os+' · '+data.arch+'\nPython '+data.python+' · '+(data.bundled?'包内环境':'外部环境')+'\n内置镜像 · '+(data.ddi?'校验通过':'校验失败，请重新解压')+'\n路线目录 · '+data.routes,'pref'));
 nodes.push(footer(btn('重新检查',()=>diagnostics('diagnostics',null,wireless),'primary')));
 dialog('设备与诊断',...nodes)
}
$('device').onclick=task(()=>diagnostics());
const names={start:'开始播放',set:'设点',reset:'回到起点',resume:'继续',pause:'暂停',stop:'停止',speed:'改变速度',loop:'切换循环',mode:'切换模式',options:'调整回放参数'};
$('logs').onclick=task(async()=>{
 let data=await api('session');
 const check=el('input');check.type='checkbox';
 const label=el('label',null,'check');label.append(check,'包含精确位置和路线名，用于重新载入');
 const events=el('div',null,'pref');
 events.textContent=data.events.slice(-15).reverse().map(r=>r.time.slice(11,19)+'   '+(names[r.event]||r.event)+(r.ok===false?' · 未确认':'')).join('\n')||'本次打开后还没有操作记录';
 dialog('会话记录',el('p','记录保留在本次进程中。默认导出不包含设备名称、标识或坐标。勾选精确位置后，使用“导入”可以恢复最近一条路线及初始播放参数。'),label,footer(btn('对比两份记录',compareSessions),btn('导出 JSON',async()=>{
  const info=await api('session',{include:check.checked});
  download('FakeLoc 会话 '+day()+'.json',JSON.stringify(info,null,2));close()
 },'primary')),el('h2','近期操作'),events)
});
function compareSessions(){
 const file=el('input');file.type='file';file.accept='.json';file.multiple=true;
 const result=el('div');
 dialog('会话对比',el('p','选择两份 FakeLoc 会话 JSON。在本机比较里程与时长，不会连接手机。'),file,result);
 file.onchange=task(async()=>{
  if(file.files.length!==2)throw Error('请一次选择两份记录');
  const logs=await Promise.all(Array.from(file.files,async f=>{
   if(f.size>12*1024*1024)throw Error('会话文件超过 12 MiB');
   const data=JSON.parse(await f.text());
   if(!data.summary||!Number.isFinite(data.summary.distance_m))throw Error('请使用包含回放统计的会话文件');
   return {...data.summary,filename:f.name,version:data.version}
  }));
  const [a,b]=logs;
  result.replaceChildren();
  for(const d of logs)result.append(el('div',d.filename+' · v'+d.version+'\n'+d.distance_m+' m · '+timeFmt(d.elapsed_s)+' · '+d.laps+' 圈 · '+(d.deterministic?'固定速度':'变速'),'pref'));
  result.append(el('b','第二份与第一份之差'),el('p','里程 '+(b.distance_m-a.distance_m).toFixed(1)+' m，时长 '+(b.elapsed_s-a.elapsed_s).toFixed(1)+' s'));
  if(a.total_m!==b.total_m||a.speed_kmh!==b.speed_kmh)result.append(el('div','两次的路线长度或速度设置不同，建议用相同参数复测。','pref warning'))
 })
}
async function versions(){
 let data=await api('versions'),nodes=[el('p','当前版本 '+data.version+' · Windows x64。选择自己信任的本地 ZIP，核对来源和指纹后可以并存安装。不会联网检查更新或自动执行新程序。')];
 nodes.push(footer(btn('检查本地安装包',async()=>{
  const r=await api('inspect_version');
  if(r.cancelled)return;
  const result=el('div',r.filename+'\n版本 '+r.version+'\nSHA-256\n'+r.sha256,'pref');
  dialog('核对安装包',result,el('p','校验值只能用于比对。请确认你信任这个版本的来源。安装会在本机新建独立目录，不会覆盖当前版本。'),footer(btn('取消',versions),btn('安装为独立副本',async()=>{
   let v=await api('install_version',{digest:r.sha256});await versions();body.prepend(el('div','已安装 '+v.installed,'pref'))
  },'primary')))
 },'primary')));
 if(data.installed.length){
  nodes.push(el('h2','已安装的其他版本'),el('p','如需切换或回退，先打开目标目录，关闭当前程序后再运行该目录中的 Start.cmd。各版本共用本机路线，使用旧版前请备份。'));
  for(const n of data.installed)nodes.push(btn('打开 '+n,()=>api('open_version',{name:n})))
 }
 nodes.push(el('h2','本次合并的功能'),el('div',data.changes.map(row=>row.join('　')).join('\n'),'pref'));
 dialog('版本管理',...nodes)
}
$('settings').onclick=()=>{
 dialog('设置与帮助',el('p','FakeLoc 2.1.1 · Windows x64'),footer(btn('设备与诊断',()=>diagnostics()),btn('镜像代理',proxyDialog),btn('版本管理',versions,'primary')),
 el('h2','离线与联网'),el('p','默认使用本地坐标网格。点击地图右上角切换高德或 OpenStreetMap。使用在线底图时会请求当前视野的地图瓦片。地名搜索经确认后发送到 Photon。'),
 el('h2','画线与回放'),el('p','“新建”后点击地图追加点，或按住鼠标连续绘制。编辑模式拖动拐点，单击节点删除。Ctrl + Z 撤销。虚线表示闭环返程。固定速度下每次按相同时间步长采样，关闭时可选位置偏移。'),
 el('h2','设备与恢复'),el('p','仅用于获授权的设备开发与演示。停止播放只停止移动。点击右上角恢复定位后，请在手机上核对。启用 90s 断连后，设备空闲时会尝试清除，暂停进度保留。断线、强制退出或恢复失败时，请重新连接并重试，必要时重启手机。'),
 el('h2','数据管理'),el('p','保存和导入的路线存储在本机。历史保留原始坐标，覆盖 GPX 会按点位重建，原有扩展信息可在历史中找回。未保存的编辑可能在退出后丢失。'))
};
async function proxyDialog(){
 const d=await api("preferences"),field=el('input');field.placeholder="http://127.0.0.1:端口";field.value=d.proxy;
 dialog('镜像下载代理',el('p','仅用于后续镜像下载。请提供可信 HTTP(S) 代理，留空将使用默认网络。'),field,footer(btn('保存',async()=>{await api("proxy",{url:field.value.trim()});close();notify("已保存代理设置")},'primary')))
}
async function mobileDialog(op='mobile_status',ip){
 const info=await api(op,{ip});
 const nodes=[el('p','用手机独立绘制、导入和演练路线。手机网页不改变系统定位，电脑的设备控制与个人路线不会共享。')];
 if(info.url){
  const qr=el('img');qr.src=info.qr;qr.alt='手机端二维码';qr.className='qr'
  nodes.push(qr,el('div',info.url,'pref'),el('p','请用同一可信局域网内的手机相机扫码。临时分享 10 分钟，已打开的页面可继续本机演练。'),footer(btn('停止分享',()=>mobileDialog('mobile_stop'),'danger')))
 }else{
  nodes.push(el('p','选择本机局域网地址，临时分享手机网页。只在私人网络中开启。'));
  for(const address of info.addresses)nodes.push(btn('分享至 '+address,()=>mobileDialog('mobile',address),'primary'))
  if(!info.addresses.length)nodes.push(el('div','请连接私人局域网后重试，或使用独立手机网页包。','pref'))
 }
 dialog('手机端 · 路线工作台',...nodes)
}
$('mobile').onclick=task(()=>mobileDialog());
function cacheDraft(){
 if(!dirty||!pts.length)return;
 try{
  sessionStorage.setItem('draft',JSON.stringify({name:current?.name||'手绘路线',points:pts,loop:$('loop').checked}))
 }catch{notify('浏览器无法保留草稿，请保存或导出后再刷新')}
}
function storedDraft(){
 try{return JSON.parse(sessionStorage.getItem('draft'))}catch{return null}
}
function forgetDraft(){
 try{sessionStorage.removeItem('draft')}catch{}
}
function reopenDraft(d){
 if(!d?.points?.length||!canEdit())return;
 close();setDraft(d);dirty=stale=true;draw();cacheDraft();notify('已恢复此窗口中未保存的路线')
}
async function init(){
 const cached=storedDraft();
 mapSource('grid');
 await poll(true);
 if(!state.route&&remembered.running)speedUI(remembered.running);
 if(state.offline)$('mapName').textContent='离线网格';
 if(cached?.points?.length&&!active()){
  reopenDraft(cached)
 }else if(!state.route&&state.lat==null){
  await refresh();
  const sample=library.find(r=>r.builtin&&r.name.includes('人民广场')&&!r.error);
  if(sample&&!dirty&&!active())setDraft(await api('route',{id:sample.id}))
 }else if(activePos&&!state.route)fit();
}
window.addEventListener('pagehide',cacheDraft);
setInterval(()=>poll(),850);
task(init)();
