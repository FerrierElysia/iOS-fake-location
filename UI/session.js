'use strict'
function send(cmd,values={}){if(bridge)bridge.postMessage({...values,cmd});else if(cmd!=='state')local('请在 iPhone 安装包中使用本机连接与演练')}
const pace=v=>{let sec=Math.round(3600/v);return !v?'—':Math.floor(sec/60)+':'+String(sec%60).padStart(2,'0')}
const duration=t=>[Math.floor(t/3600),Math.floor(t%3600/60),Math.floor(t%60)].map(n=>String(n).padStart(2,'0')).join(':')
function connection(s){
 $('auto').checked=!!s.auto;$('observe').checked=!!s.observe
 $('source').textContent=s.source||'未检测'
 $('proof').textContent=s.code||''
 const missing=s.pairStatus===-25300
 $('keyStatus').textContent=s.configured?'✓ USB 配对已读回':!bridge?'预览模式':missing?'未找到配对（-25300）':s.pairStatus===-67002?'配对格式异常（-67002）':'配对读取异常（'+s.pairStatus+'）'
 $('keyStatus').className=s.configured?'ok':''
 $('recheck').disabled=!bridge||s.working||s.connected
 $('provision').hidden=!!s.configured||(!missing&&!!bridge);$('tunnel').hidden=!s.configured
 $('accept').disabled=!s.code||s.working
 $('auto').disabled=$('observe').disabled=!bridge||s.working
 $('request').disabled=!!s.code||!bridge||s.working
 $('wgMode').classList.toggle('current',!s.external)
 $('extMode').classList.toggle('current',!!s.external)
 $('wgSteps').hidden=!!s.external;$('extTip').hidden=!s.external
 $('profile').textContent=s.hasProfile?'重新导出配置':'生成配置'
 $('discardProfile').disabled=!s.fileExists||s.working
 $('profileTip').textContent=s.fileExists?'导入后请删除临时文件。内含密钥，请勿分享。':s.hasProfile?'已导入 FakeLoc5 可直接准备连接，无需重新导入。':'先生成配置。仅为 10.7.0.1 添加本机路由。'
 const waiting=s.prepareSeconds>0,ready=s.wgReady&&s.linkUp
 $('prepare').disabled=!s.hasProfile||s.working||s.connected||waiting
 $('prepare').textContent=waiting?'准备中 · '+s.prepareSeconds+' 秒':s.prepared?'重新准备':'② 准备连接'
 $('linkNote').textContent=s.connected?'本机已连接。使用结束后先恢复原位。':ready?`握手成功 · ${s.profileVersion?'FakeLoc'+s.profileVersion:'接口已就绪'}`:s.wgReady?'收到握手，等待隧道接口':s.linkUp?'已有隧道接口，等待握手':waiting?'现在去开启 FakeLoc5，随后立即返回。':'点准备后尽快切换到隧道客户端。iOS 可能提前暂停应用。'
 $('endpointNote').textContent=s.endpointNote||'连接时自动查询本机公布的端口'
 $('lookup').disabled=!!(s.working||s.connected||s.prepareSeconds>0)
 $('port').disabled=!!(s.working||s.connected)
 $('diagnostic').hidden=!s.diagnostic
 $('diagnostic').textContent=s.diagnostic||''
 $('linkNote').className=ready?'ok':''
 $('wgMode').disabled=$('extMode').disabled=$('profile').disabled=$('connect').disabled=$('mount').disabled=!!(s.working||s.connected)
 if(!s.external && (!s.hasProfile || waiting&&!ready))$('connect').disabled=$('mount').disabled=true
 $('erase').disabled=!!(!bridge||s.connected||s.active||s.uncertain||s.working)

 $('request').textContent=s.code?'已生成':'生成确认码'
 if(s.preview&&s.playing)for(const id of ['connect','mount','prepare','erase'])$(id).disabled=true
}
function measure(s){
 const cells=[['累计 km',((s.travelled||0)/1000).toFixed(2)],['运动时长',duration(s.elapsed||0)],['速度 km/h',(s.velocity||0).toFixed(1)],['完成圈数',String(s.laps||0)],['配速 / km',pace(s.velocity)],['步频 / 分',String(Math.round(s.spm||0))],['步幅 m',(s.stride||0).toFixed(2)],['估算步数',String(Math.floor(s.steps||0))]]
 for(let [id,n] of [['metrics',4],['numbers',8]]){
  const list=cells.slice(0,n).map(([title,v])=>{let box=el('span',v);box.append(el('small',title));return box})
  $(id).replaceChildren(...list)
 }
}
function refresh(){
 const s=state,running=!!s.playing,blocked=s.working||s.uncertain
 connection(s)
 showBackground(s)
 $('settings').className=s.uncertain?'warn':s.connected?'ready':''
 $('status').textContent=s.uncertain?'待恢复':s.working?'处理中':s.connected?'已连接':s.preview?'演练':!bridge?'预览':'未连接'
 $('single').classList.toggle('current',!modeRoute);$('multi').classList.toggle('current',modeRoute)
 for(const id of ['single','multi','search','library'])$(id).disabled=running
 $('pointForm').hidden=modeRoute;$('routeForm').hidden=!modeRoute
 $('pointName').textContent=pointName;$('readout').textContent=fmt(point)+'  ·  WGS-84';$('favorite').classList.toggle('on',favoriteIndex()>=0)
 $('toolBar').hidden=running||!modeRoute
 all('[data-tool]').forEach(b=>b.classList.toggle('on',tool===b.dataset.tool))
 $('undo').disabled=!historyPts.length;$('redo').disabled=!redoPts.length
 $('name').textContent=title+(dirty?' ·':'')+'  ›'
 $('distance').textContent=pts.length+' 点  ·  '+km(distance)+'  ·  '+names[opts.mode]+' '+opts.speed+' km/h'
 $('loopBtn').classList.toggle('on',opts.loop)
 $('save').disabled=pts.length<2
 $('progress').hidden=$('metrics').hidden=!running;$('routeRow').hidden=running
 $('progress').value=s.total?s.meters/s.total:0
 measure(s)
 $('mapHint').textContent=running?(s.preview?'本地演练 · ':'')+(s.paused?'已暂停':names[opts.mode]+'  '+(opts.mode<2?pace(s.velocity)+' / km  ·  '+Math.round(s.spm||0)+' 步/分':(s.velocity||0).toFixed(1)+' km/h'))+(opts.loop&&opts.rounds?' · 目标 '+opts.rounds+' 圈':''):!modeRoute?'':tool==='edit'?'拖动调整 · 点节点删除 · 点空白插入':tool==='draw'?'轻点加点 · 拖动连续画线':pts.length?'浏览路线 · 点击下方名称打开工具':'选择画线或载入路线'
 const label=running?s.paused?'继续':'暂停':!s.connected?'连接本机':modeRoute?'开始播放':'设置位置'
 $('go').replaceChildren(icon(running&&!s.paused?'pause':!s.connected&&!running?'link':modeRoute?'play':'pin'),document.createTextNode(label))
 $('go').disabled=!!blocked;$('stop').hidden=!running
 $('clear').disabled=!(s.connected||s.preview||s.uncertain||s.active)
 $('clear').textContent=s.preview?'退出演练':s.uncertain?'重试恢复':'恢复原位'
 $('ticker').hidden=!(s.seconds>=0);$('timer').textContent=Math.ceil(s.seconds)+' 秒后恢复原位'
 $('sessionSummary').textContent=s.diagnostic||s.endpointNote||''
 $('followOption').checked=follow;$('follow').classList.toggle('on',!!follow&&running)
 $('backStart').disabled=!running
 live()
}
window.onPhone=s=>{
 const was=state;state=s;syncInsets(s.screen);record(was,s)
 if(s.playing&&!was.playing){modeRoute=true;persist()}
 if(s.playing){modeRoute=true;tool='pan';map.dragging.enable();map.doubleClickZoom.enable();$('map').classList.remove('draw')}
 if(s.playing!==was.playing||s.closing!==was.closing)redraw();else refresh()
 if(s.notice!==was.notice||s.working||s.uncertain)local(s.notice)
 if(!s.configured&&s.code&&!was.code)$('proof').scrollIntoView({block:'nearest'})
 if(s.connected&&!was.connected)close('sheet')
 if(s.diagnostic&&s.diagnostic!==was.diagnostic&&$('sheet').open)$('diagnostic').scrollIntoView({block:'nearest'})
 if(s.playing&&!s.paused&&follow&&good(s.point)){
  const p=map.latLngToContainerPoint(project(s.point))
  const box=mapWindow()
  if(p.y<box.top||p.y>box.bottom||p.x<box.left||p.x>box.right)focusPoint(s.point)
 }
}
$('request').onclick=()=>send('request');$('accept').onclick=()=>send('import')
$('erase').onclick=()=>ask('移除本机配对','请同步移除隧道客户端里的 FakeLoc5 配置。将删除手机端的配对和映像，再次配置需要电脑。',()=>send('erase'))
$('auto').onchange=()=>send('auto',{on:$('auto').checked})
$('observe').onchange=()=>send('observe',{on:$('observe').checked})
$('lookup').onclick=()=>{$('port').value='';send('lookup')}
$('recheck').onclick=()=>send('recheck')
$('prepare').onclick=()=>send('prepare')
$('profile').onclick=()=>send('profile')
$('discardProfile').onclick=()=>send('discardProfile')
$('wgMode').onclick=()=>send('external',{on:false})
$('extMode').onclick=()=>send('external',{on:true})
$('connect').onclick=()=>send('connect',{port:+$('port').value})
$('mount').onclick=()=>ask('挂载开发者映像','将联网向 Apple 申请此设备的开发映像授权。请保持解锁并等待。',()=>send('mount',{port:+$('port').value}))
$('clear').onclick=()=>send('clear')

function start(preview=false){
 if(!modeRoute||pts.length<2||dist(pts,false)<.5)return warn('请先绘制至少两个不同节点')
 if(state.connected&&preview)return warn('本地演练需要先恢复并断开设备会话')
 leave();setTool('pan');send('play',{points:pts,...opts,preview})
}
$('go').onclick=()=>{
 if(state.playing)return send('pause')
 if(!state.connected)return openOnly('sheet')
 if(modeRoute)return start()
 if(good(point))send('set',{lat:point[0],lng:point[1]})
}
$('stop').onclick=()=>send('stop')
$('rehearse').onclick=()=>start(true)
$('backStart').onclick=$('restart').onclick=()=>{leave();send('restart')}
$('metrics').onclick=()=>openOnly('stats')
$('settings').onclick=()=>openOnly('sheet')
$('follow').onclick=()=>{
 if(!state.playing){if(good(state.point))focusPoint(state.point,17);else fit();return}
 follow=!follow;put('fl.follow',follow);refresh()
 if(follow&&good(state.point))focusPoint(state.point)
 local(follow?'已跟随播放位置':'已关闭跟随')
}
$('followOption').onchange=()=>{follow=$('followOption').checked;put('fl.follow',follow);refresh()}
let editingMode=0
function toggleMotion(){
 $('gait').hidden=$('driftLabel').hidden=editingMode>=2
 $('fluctuate').hidden=$('fixed').checked
 $('rounds').disabled=!$('loop').checked
 $('offset').disabled=!$('jitter').checked
 $('motionTip').textContent=$('fixed').checked?'每次按 0.5 秒匀速推进。关闭加速、减速、停车和坐标偏移。':editingMode<2?'包含起步、步态变化和长距离衰减。配速波动控制节奏变化，偏移独立于累计里程。':editingMode===2?'骑行速度随时间轻微波动。':'模拟行车速度起伏和临时停车。'
}
function speedChanged(){
 const v=+$('speed').value,c=+$('cadence').value
 $('pace').value=pace(v)
 $('stride').value=c>0?+(v*1000/60/c).toFixed(4):''
}
function fillMotion(o){
 editingMode=o.mode
 for(let id of ['speed','cadence','drift','offset','rounds'])$(id).value=o[id]
 for(let id of ['loop','jitter','fixed'])$(id).checked=o[id]
 all('#modes button').forEach((b,i)=>b.classList.toggle('current',editingMode===i))
 toggleMotion();speedChanged()
}
function settingsMotion(){fillMotion(opts);openOnly('motion')}
$('adjust').onclick=$('tune').onclick=settingsMotion
all('#modes button').forEach((b,i)=>b.onclick=()=>{
 if(editingMode===i)return
 let def=defaults(i)
 if(+$('speed').value!==defaults(editingMode).speed)def.speed=+$('speed').value
 fillMotion({...def,loop:$('loop').checked,rounds:+$('rounds').value,fixed:$('fixed').checked,jitter:$('jitter').checked})
})
$('defaultMode').onclick=()=>fillMotion({...defaults(editingMode),loop:$('loop').checked,rounds:+$('rounds').value})
$('speed').oninput=speedChanged
$('stride').oninput=$('cadence').oninput=()=>{
 let v=+$('cadence').value*+$('stride').value*.06
 $('speed').value=+v.toFixed(4);$('pace').value=pace(v)
}
$('pace').onchange=()=>{
 let m=/^(\d{1,3})[:：]([0-5]\d)$/.exec($('pace').value.trim())
 if(!m||!(+m[1]+ +m[2])){$('speed').value='';return}
 $('speed').value=+(3600/(m[1]*60+ +m[2])).toFixed(4);speedChanged()
}
for(let id of ['loop','jitter','fixed'])$(id).onchange=toggleMotion
function applyOptions(next){
 if(!allowed(next))return warn('请检查速度 0.1–300 km/h、步频 40–240、波动与偏移 0–30、圈数 0–999')
 opts=next;dirty=dirty||pts.length>0;leave();persist();redraw()
 if(state.playing)send('configure',opts)
}
$('apply').onclick=()=>{
 let o={mode:editingMode}
 for(let id of ['speed','cadence','drift','offset','rounds'])o[id]=$(id).value===''?NaN:+$(id).value
 for(let id of ['loop','jitter','fixed'])o[id]=$(id).checked
 applyOptions(o)
}
$('loopBtn').onclick=()=>{applyOptions({...opts,loop:!opts.loop});local(opts.loop?'已开启循环 · 沿闭合段回到起点':'已关闭循环 · 停在终点')}
$('menu').onclick=()=>{
 let box=$('sideActions');box.replaceChildren()
 const add=(t,ic,fn,sub='')=>row(box,t,sub,ic,fn)
 add('连接与设置','link',()=>openOnly('sheet'),$('status').textContent)
 add('地图底图','layers',layers,{gaode:'高德地图',osm:'OpenStreetMap',grid:'坐标网格'}[source])
 if(!state.playing){add('收藏与搜索','star',searchPanel);add('坐标设点','pin',coords);add('路线库','book',()=>shelf())}
 add('路线工具','nodes',()=>{modeRoute=true;setTool('pan');editor()})
 add('运动与循环','tune',settingsMotion,names[opts.mode]+' · '+opts.speed+' km/h')
 add('运动数据','stats',()=>openOnly('stats'))
 add('会话记录与对比','book',journal)
 if(!state.playing&&!state.connected&&pts.length>=2)add('本地演练','play',()=>{modeRoute=true;start(true)},'不改变手机位置')
 openOnly('drawer')
}
new ResizeObserver(()=>document.documentElement.style.setProperty('--deck',$('dock').offsetHeight+'px')).observe($('dock'))
mapSource(get('fl.layer','gaode'),false);fit();watchScreen();send('state')
document.addEventListener('visibilitychange',()=>{if(!document.hidden)send('state')})
