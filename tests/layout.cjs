const path=require('node:path'),assert=require('node:assert/strict'),{chromium,webkit}=require('playwright'),{pathToFileURL}=require('node:url')
;(async()=>{
 const useWebKit=process.argv.includes("--webkit")
 const browser=useWebKit?await webkit.launch():await chromium.launch({executablePath:process.env.EDGE_PATH||path.join(process.env['ProgramFiles(x86)'],'Microsoft/Edge/Application/msedge.exe')})
 try{
  const p=await browser.newPage({viewport:{width:393,height:852},isMobile:true,hasTouch:true})
  const errors=[]
  p.setDefaultTimeout(4200)
  p.on('pageerror',e=>errors.push(e.message))
  await p.addInitScript(()=>{
   localStorage.setItem('fl.layer','"grid"')
   const data={configured:true,connected:true,active:false,allowBackground:true,continuous:false,permission:0,point:[],seconds:-1,
     notice:'已连接本机',screen:[393,852,59,0,34,0]}
   window.report=m=>{Object.assign(data,m);onPhone(structuredClone(data))}
   window.webkit={messageHandlers:{phone:{postMessage(m){
    if(m.cmd==='state')report({})
    else if(m.cmd==='library')onLibrary(m.seq,{ok:true,value:''})
    else if(m.cmd==='background')report({allowBackground:m.on,continuous:m.on&&data.permission===4})
   }}}}
  })
  await p.goto(pathToFileURL(path.resolve('UI/index.html')).href)
  const sizes=[[393,852,59,0,34,0],[852,393,0,59,21,59],[320,568,20,0,0,0],[568,320,0,0,0,0],[375,667,20,0,0,0],[667,375,0,0,0,0],[430,932,59,0,34,0],[932,430,0,59,21,59],[375,812,44,0,34,0],[812,375,0,44,21,44],[393,852,59,0,34,0]]
  assert.equal(await p.isVisible('#activity'),false)
  await p.evaluate(()=>{loadRoute(examples[0]);report({active:true,playing:true,paused:false,elapsed:60,spm:172,velocity:10,total:500,meters:166,travelled:166,point:pts[0],notice:'路线播放中'})})
  assert.match(await p.innerText('#activity'),/等待/)
  await p.evaluate(()=>report({permission:4,continuous:true,source:'软件模拟',lastBackground:{seconds:60,writes:120,meters:166.667,gap:.551,checkins:60,simulated:59,interrupted:false,failed:false}}))
  for(const s of sizes){
   const [w,h,t,r,b,l]=s
   await p.setViewportSize({width:w,height:h})
   await p.evaluate(s=>{report({screen:s});window.dispatchEvent(new Event('pageshow'))},s)
   await p.waitForTimeout(507)
   let info=await p.evaluate(()=>{
    const rect=q=>document.querySelector(q).getBoundingClientRect().toJSON()
    const x=innerWidth/2,y=innerHeight-2
    const painted=[...document.querySelectorAll('#map .leaflet-tile-loaded')].some(n=>{const r=n.getBoundingClientRect();return r.left<=x&&r.right>=x&&r.top<=y&&r.bottom>=y})
    return {m:rect('#map'),size:map.getSize(),painted,atEdge:!!document.elementFromPoint(x,y)?.closest('#map'),
     dock:rect('#dock'),rail:rect('#rail'),strip:rect('#strip'),head:rect('header'),box:mapWindow()}
   })
   const {m,size,painted,atEdge,dock,rail,strip,head,box}=info
   const msg=JSON.stringify({w,h,info})
   if(w===852||w===568||w===393)await p.screenshot({path:'build/'+(useWebKit?'webkit-':'')+(w===393?'bg-active':w===852?'landscape':'compact')+'.png'})
   assert.ok(!m.x&&!m.y&&m.width===w&&m.height===h&&size.x===w&&size.y===h&&painted&&atEdge,msg)
   assert.ok(dock.bottom<=h-b&&head.top>=t&&dock.left>=l&&rail.right<=w-r&&strip.bottom<dock.top,msg)
   assert.ok((h>w?rail.bottom<dock.top:rail.left>dock.right)&&box.right>box.left&&box.bottom>box.top,msg)
  }
  await p.tap('#activity')
  assert.match(await p.innerText('#runHint'),/后台已启用/)
  assert.match(await p.innerText('#runFigures'),/120 次/)
  assert.match(await p.innerText('#runFigures'),/166.7 m/)
  assert.match(await p.innerText('#runEvidence'),/59 次带模拟标记/)
  await p.waitForTimeout(300);await p.screenshot({path:'build/'+(useWebKit?'webkit-':'')+'bg-report.png'})
  await p.tap('#runBackgroundDetail')
  assert.equal(await p.isChecked('#runBackground'),false)
  assert.match(await p.innerText('#runHint'),/仅前台/)
  await p.tap('#runBackgroundDetail')
  assert.equal(await p.isChecked('#runBackground'),true)
  await p.evaluate(()=>report({permission:2,continuous:false,lastBackground:{seconds:43,writes:2,meters:3,gap:40,interrupted:true}}))
  assert.match(await p.innerText('#runHint'),/隐私与安全性/)
  assert.match(await p.innerText('#runSummary'),/超过 2 秒/)
  await p.evaluate(()=>report({preview:true,connected:false}))
  assert.equal(await p.isVisible('#activity'),false)
  assert.match(await p.innerText('#runHint'),/演练/)
  assert.deepEqual(errors,[])
  console.log('PASS full-height tile coverage + safe controls on',sizes.length,'viewports, rotation, activity report, authorization, preference and interruption')
 }finally{await browser.close()}
})().catch(e=>{console.error(e);process.exitCode=1})
