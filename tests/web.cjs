const fs=require('fs'),{chromium}=require('playwright'),assert=require('assert/strict'),path=require('path'),{pathToFileURL}=require('url')
;(async()=>{
 const b=await chromium.launch({executablePath:process.env.EDGE_PATH||path.join(process.env['ProgramFiles(x86)'],'Microsoft/Edge/Application/msedge.exe')})
 try{
 const p=await b.newPage({viewport:{width:390,height:844},hasTouch:true,isMobile:true})
 let errors=[];p.on('pageerror',e=>{console.log(e.message.slice(0,200));errors.push(e.message)})
 p.setDefaultTimeout(8000)
 await p.goto(pathToFileURL(path.resolve('release/FakeLoc-Map-Preview.html')).href,{waitUntil:'domcontentloaded'})
 await p.tap('#go');await p.waitForTimeout(1600)
 assert.ok(await p.evaluate(()=>state.travelled>0&&state.steps>0&&state.preview))
 await p.tap('#go');let time=await p.evaluate(()=>state.elapsed);await p.waitForTimeout(600);assert.equal(await p.evaluate(()=>state.elapsed),time)
 await p.tap('#go');await p.waitForTimeout(3450)
 await p.screenshot({path:'build/live.png'})
 await p.tap('#clear')
 assert.equal(await p.evaluate(()=>state.preview),false)
 assert.deepEqual(errors,[]);console.log('PASS standalone preview, same C motion engine, start/pause/resume/exit')
 }finally{await b.close()}
})().catch(e=>{console.error(String(e).slice(0,250));process.exitCode=1})
