'use strict'
// UIKit sends points in the app window. Only the controls avoid the safe areas.
// Keeping the underlying map at full height avoids a second bottom inset on iOS.
let screenKey='',layoutFrame=0,settleID=0,oldWide=null
const widePhone=()=>matchMedia('(orientation: landscape) and (max-height: 550px)').matches
function mapWindow(){
 const size=map.getSize(),dock=$('dock').getBoundingClientRect(),rail=$('rail').getBoundingClientRect()
 const wide=widePhone(),root=getComputedStyle(document.documentElement)
 let left=wide?dock.right+20:30,right=rail.left-20
 let top=wide?26:$('strip').getBoundingClientRect().bottom+20
 let bottom=wide?size.y-parseFloat(root.getPropertyValue('--safe-b')||'0')-30:dock.top-38
 if(right-left<76){left=20;right=size.x-20}
 if(bottom-top<76){top=80;bottom=size.y-75}
 return {left,right,top,bottom}
}
function updateMapSize(){
 layoutFrame=0
 if(document.hidden||!$('map').clientWidth||!$('map').clientHeight)return
 const next=widePhone(),rotated=oldWide!==null&&oldWide!==next
 oldWide=next
 map.invalidateSize({animate:false,pan:true,debounceMoveend:true})
 if(rotated&&state.playing&&follow&&good(state.point))focusPoint(state.point)
 else if(rotated&&!stroke)fit()
}
function refreshScreen(){
 if(!layoutFrame)layoutFrame=requestAnimationFrame(updateMapSize)
 clearTimeout(settleID)
 settleID=setTimeout(()=>{if(!layoutFrame)layoutFrame=requestAnimationFrame(updateMapSize)},240)
}
function syncInsets(frame){
 if(!Array.isArray(frame)||frame.length!==6||!frame.every(x=>Number.isFinite(x)&&x>=0)||!frame[0]||!frame[1])return
 let key=frame.join(',')
 if(key===screenKey)return
 screenKey=key
 const root=document.documentElement
 ;['--win-w','--win-h','--safe-t','--safe-r','--safe-b','--safe-l'].forEach((name,i)=>root.style.setProperty(name,frame[i]+'px'))
 refreshScreen()
}
function watchScreen(){
 new ResizeObserver(refreshScreen).observe($('map'))
 for(let ev of ['orientationchange','resize','pageshow','focus'])window.addEventListener(ev,refreshScreen)
 window.visualViewport?.addEventListener('resize',refreshScreen)
 document.addEventListener('visibilitychange',()=>{if(!document.hidden)refreshScreen()})
 refreshScreen()
}
function showBackground(s){
 const enabled=s.allowBackground!==false,denied=[1,2].includes(s.permission)
 const testing=!!(s.active||s.playing||s.sending)
 const allowed=enabled&&s.continuous&&!denied&&!s.preview
 for(const id of ['runBackground','runBackgroundDetail']){
  $(id).checked=!!bridge&&enabled
  $(id).disabled=!bridge||!!s.working
 }
 const message=!bridge?'网页只支持前台演练。请在 iPhone 安装包中查看后台记录。':
  s.preview?'本地演练只在前台运行。退出演练并连接本机后可在后台播放。':
  !enabled?'已选仅前台运行。切到其他 App 时会暂停路线。':
  denied?'请在「设置 → 隐私与安全性 → 定位服务 → FakeLoc」允许使用 App 期间定位。':
  allowed?'后台已启用，可以切到地图查看。iOS 会显示定位指示。':
  testing&&s.permission===0?'请允许使用 App 期间定位，授权完成后再切到地图。':
  testing?'后台尚未就绪，请先保持在前台并检查定位权限。':
  '设点或播放时自动启动后台定位，恢复原位后结束。'
 $('bgHint').textContent=$('runHint').textContent=message
 const r=s.lastBackground||{},delayed=r.interrupted||r.failed
 const chip=$('activity')
 chip.hidden=!bridge||!testing||!!s.preview||!!s.uncertain
 chip.classList.toggle('ready',!!allowed&&!delayed)
 chip.querySelector('span').textContent=allowed?(delayed?'后台已启用 · 上次有中断，查看记录':'后台已启用 · 可切到地图'):!enabled?(s.playing?'仅前台 · 切换将暂停':'仅前台 · 查看设置'):denied?'定位权限关闭 · 查看设置':'等待后台定位授权'
 $('sourceDetail').textContent='当前定位来源 · '+(s.source||'未检测')
 const done=r.seconds>0
 $('runFigures').hidden=$('runEvidence').hidden=!done
 $('runEvidence').textContent=r.checkins?'iOS 返回 '+r.checkins+' 次定位更新，其中 '+(r.simulated||0)+' 次带模拟标记。':'这段时间没有收到 iOS 定位回调，请在地图中核对位置。'
 $('runSummary').textContent=!done?'还没有后台运行记录。请先在本机设点或播放路线。':
  r.failed?'上次会话中断，请检查隧道连接及恢复状态。':r.interrupted?'上次后台播放出现超过 2 秒的间隔。已按实际成功发送的进度统计。':
  r.writes?'发送次数与系统定位回调分别统计。请同时用地图核对实际显示。':'没有新的位置指令。定点和暂停时不会重复设点。'
 if(done){
  const pairs=[['后台时长',duration(r.seconds)],['成功发送',r.writes+' 次'],['路线推进',r.meters.toFixed(1)+' m'],['最长间隔',r.gap.toFixed(1)+' s']]
  $('runFigures').replaceChildren(...pairs.map(([name,value])=>{const item=el('span',value);item.append(el('small',name));return item}))
 }
 $('checkRun').textContent=done?'上次后台 '+duration(r.seconds)+' · '+r.writes+' 次发送  ›':'查看后台记录  ›'
}
for(const id of ['runBackground','runBackgroundDetail'])$(id).onchange=()=>send('background',{on:$(id).checked})
$('activity').onclick=$('checkRun').onclick=()=>openOnly('runStatus')

