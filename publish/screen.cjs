const {chromium}=require('playwright'),path=require('node:path'),{pathToFileURL}=require('node:url'),fs=require('node:fs')
;(async()=>{
 const b=await chromium.launch({executablePath:path.join(process.env['ProgramFiles(x86)'],'Microsoft/Edge/Application/msedge.exe')})
 try{
 const p=await b.newPage({viewport:{width:390,height:844},isMobile:true,hasTouch:true,deviceScaleFactor:2})
 fs.mkdirSync('tmp/pdfs',{recursive:true})
 await p.addInitScript(()=>{
  localStorage.setItem('fl.layer','"grid"')
  window.webkit={messageHandlers:{phone:{postMessage(m){
   if(m.cmd==='library')onLibrary(m.seq,{ok:true,value:''})
   if(m.cmd==='state')onPhone({connected:false,configured:false,pairStatus:-25300,notice:'点选地图或输入 WGS-84 坐标',point:[],seconds:-1,allowBackground:true,permission:0,screen:[390,844,47,0,34,0]})
  }}}}
 })
 await p.goto(pathToFileURL(path.resolve('UI/index.html')).href)
 await p.tap('#settings')
 for (const [name,settings] of Object.entries({
  first:{notice:'请先完成首次配置'},
  paired:{configured:true,pairStatus:0,notice:'已导入配对与开发映像',hasProfile:false,fileExists:false},
  ready:{prepared:true,hasProfile:true,fileExists:false,linkUp:true,wgReady:true,profileVersion:5,notice:'本机隧道握手成功',endpointNote:'有 Wi-Fi 接口'}
 })){
  await p.evaluate(opts=>{onPhone({...state,...opts});$('sheet').scrollTop=0},settings)
  await p.waitForTimeout(400)
  await p.screenshot({path:'tmp/pdfs/'+name+'.png'})
 }
 }finally{await b.close()}
})().catch(e=>{console.error(e);process.exitCode=1})
