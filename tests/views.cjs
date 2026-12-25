const path=require('path'),{chromium}=require('playwright'),{pathToFileURL}=require('url')
;(async()=>{
 const b=await chromium.launch({executablePath:process.env.EDGE_PATH||path.join(process.env['ProgramFiles(x86)'],'Microsoft/Edge/Application/msedge.exe'),headless:true})
 try{
 const p=await b.newPage({viewport:{width:390,height:844},isMobile:true,hasTouch:true})
 p.on('pageerror',e=>console.error(e.message))
 let ok=0,fail=0
 p.on('response',r=>{if(r.url().includes('autonavi'))ok++})
 p.on('requestfailed',r=>{if(!fail++)console.log(r.failure().errorText)})
 await p.addInitScript(()=>{
  window.webkit={messageHandlers:{phone:{postMessage(m){
   if(m.cmd==='library')onLibrary(m.seq,{ok:true,value:''})
   if(m.cmd==='state')onPhone({connected:true,configured:true,notice:'已连接本机',point:[],seconds:-1,allowBackground:true,permission:4,screen:[390,844,47,0,34,0]})
  }}}}
 })
 await p.goto(pathToFileURL(path.resolve('UI/index.html')).href,{timeout:35000})
 const shot=async name=>{await p.waitForTimeout(900);await p.screenshot({path:'build/'+name+'.png'})}
 if(await p.evaluate(()=>source)!=='gaode'||!ok)throw Error('online AMap tiles unavailable')
 await shot('home')
 await p.evaluate(()=>loadRoute(examples[0]))
 await p.waitForTimeout(2800)
 await shot('route')
 await p.tap('#menu');await shot('drawer')
 await p.tap('#drawer [data-close]');await p.tap('#tune');await shot('options')
 await p.evaluate(()=>{
  leave()
  const d=10/3.6*60,point=pts[0].map((n,i)=>n+(pts[1][i]-n)*d/lengths[1])
  onPhone({...state,playing:true,active:true,continuous:true,meters:d,travelled:d,total:distance,velocity:10,elapsed:60,spm:172,point,
    notice:'路线播放中',source:'系统标记为模拟',lastBackground:{seconds:60,writes:120,meters:d,checkins:57,simulated:57,gap:.585}})
 })
 await p.waitForTimeout(2200)
 await shot('map-active')
 const covered=await p.evaluate(()=>source==='gaode'&&[3,innerWidth/2,innerWidth-3].every(x=>[...document.querySelectorAll('#map img.leaflet-tile-loaded')].some(el=>{
   const r=el.getBoundingClientRect();return el.naturalWidth>0&&r.left<=x&&r.right>=x&&r.top<innerHeight-1&&r.bottom>=innerHeight-1
 })))
 if(!covered)throw Error('missing online tiles at bottom edge')
 await p.tap('#activity');await shot('map-report')
 console.log('map tiles',ok,fail,await p.evaluate(()=>source))
 }finally{await b.close()}
})().catch(e=>{console.error(e);process.exitCode=1})
