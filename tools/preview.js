// Loaded by the standalone HTML only. No device bridge or device API in this document.
;(()=>{
 const mod=new WebAssembly.Module(Uint8Array.from(atob('WASM_DATA'),c=>c.charCodeAt(0)))
 const wasm=new WebAssembly.Instance(mod,{}).exports
 wasm._initialize?.()
 let tick=0,s={preview:false,point:[],notice:'电脑预览 · 仅在地图上演练',seconds:-1},opt
 function configure(v,count){
  if(!wasm.options(v.mode,v.rounds,+v.fixed,+v.jitter,+v.loop,v.speed,v.cadence,v.drift,v.offset,count))throw Error('请检查路线和运动设置')
  opt=v
 }
 function publish(dt){
  let [lat,lng,elapsed,velocity,steps,spm,stride,laps,travelled,meters,total,done,closing]=new Float64Array(wasm.memory.buffer,wasm.step(dt),13)
  Object.assign(s,{elapsed,velocity,steps,spm,stride,laps,travelled,meters,total,done:!!done,closing:!!closing,point:[lat,lng]})
  if(done){s.playing=false;s.notice='演练结束';clearInterval(tick)}
  window.onPhone({...s})
 }
 function play(){
  if(pts.length<2||dist(pts,false)<.5)return warn('请先画线或在路线库载入一条路线')
  clearInterval(tick);modeRoute=true;leave();setTool('pan')
  pts.forEach(([a,b],i)=>wasm.add(i,a,b))
  configure(opts,pts.length)
  s={playing:true,paused:false,preview:true,seconds:-1,notice:'本地演练中，未修改手机位置'}
  publish(0);tick=setInterval(()=>{if(!s.paused&&!document.hidden)publish(.5)},500)
 }
 send=(cmd,v={})=>{
  if(cmd==='play')return play()
  if(cmd==='pause'){s.paused=!s.paused;s.notice=s.paused?'演练已暂停':'继续演练';if(s.paused)s.velocity=s.spm=0}
  else if(cmd==='stop'){clearInterval(tick);s.playing=false;s.notice='已停止演练'}
  else if(cmd==='clear'){clearInterval(tick);s={preview:false,point:[],seconds:-1,notice:'已退出演练'}}
  else if(cmd==='restart')return play()
  else if(cmd==='configure'){configure(v,0);s.notice='已调整运动设置'}
  else if(cmd!=='state')return
  window.onPhone({...s})
 }
 const original=refresh
 refresh=()=>{
  original()
  if(!state.playing)$('go').replaceChildren(icon(modeRoute?'play':'pin'),document.createTextNode(modeRoute?'本地演练':'预览选点'))
  $('status').textContent='仅预览'
 }
 $('go').onclick=()=>{if(state.playing)send('pause');else if(modeRoute)play();else{s.point=point.slice();s.notice='仅预览地图位置，不会修改手机';send('state')}}
 $('settings').onclick=()=>warn('浏览器只提供地图编辑、搜索和运动演练。连接本机请使用 iPhone 安装包。')
 if(!prev)loadRoute(examples[0])
 refresh()
})()
