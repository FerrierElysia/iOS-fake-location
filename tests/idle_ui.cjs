// Run against a clean 2.1.1 extraction, using a local-only preview and a temporary profile.
const cp=require('child_process'),assert=require('assert/strict'),path=require('path'),fs=require('fs'),os=require('os')
const {chromium}=require('playwright')
const root=path.resolve(process.argv[2]||'product'),out=process.cwd()
const folder=fs.mkdtempSync(path.join(os.tmpdir(),'FakeLoc-Idle-'))
const svc=cp.spawn(path.join(root,'python/python.exe'),['-B','-u',path.join(root,'app/fakelocd.py'),'--offline','--port','0'],{cwd:root,env:{...process.env,LOCALAPPDATA:folder,USBMUXD_SOCKET_ADDRESS:'127.0.0.1:0',PYMOBILEDEVICE3_USBMUX:'127.0.0.1:0'},windowsHide:true})
let token,url,browser,log=[]
function record(msg){console.log(msg);log.push(msg);fs.writeFileSync(path.join(out,'idle-ui.txt'),log.join('\n')+'\n')}
async function run(){
  url=await new Promise((ok,bad)=>{svc.stdout.on('data',d=>{const m=d.toString().match(/http:\/\/127\.0\.0\.1:\d+\//);if(m)ok(m[0])});svc.once('exit',bad)})
  browser=await chromium.launch({executablePath:process.env.EDGE_PATH||path.join(process.env["ProgramFiles(x86)"],'Microsoft/Edge/Application/msedge.exe'),headless:true})
  const p=await browser.newPage({locale:'zh-CN',viewport:{width:1320,height:840}})
  await p.route('**/*',r=>r.request().url().startsWith(url)?r.continue():r.abort())
  await p.goto(url);token=await p.locator('meta[name="fakeloc-session"]').getAttribute("content")
  await p.waitForFunction(()=>state.offline&&state.preview&&pts.length===8)
  await p.click('#play')
  await p.waitForFunction(()=>state.playing&&state.distance_m>4)
  await p.click('#play')
  await p.waitForFunction(()=>state.paused)
  const t=performance.now()
  async function sample(name){
    const row=await p.evaluate(()=>({preview:state.preview,offline:state.offline,paused:state.paused,idle:state.idle_seconds,progress:state.distance_m,route:!!state.route,points:pts.length,phase:document.querySelector('#phase').textContent,button:document.querySelector('#play').textContent,notice:state.notice}))
    record(name+' '+((performance.now()-t)/1000).toFixed(1)+'s '+JSON.stringify(row))
    await p.screenshot({path:path.join(out,name+'.png')})
    return row
  }
  let early=await sample("pauseStart")
  await p.waitForTimeout(94000)
  let late=await sample("pause94")
  assert(early.paused&&late.paused&&late.idle===null&&late.progress===early.progress)
  await p.click('#play')
  await p.waitForFunction(t=>state.playing&&state.distance_m>t,early.progress)
  await sample('resumed')
  console.log('PASS pause past 90s')
}
run().catch(e=>{console.error(e);process.exitCode=1}).finally(async()=>{
 if(browser)await browser.close()
 if(url)await fetch(url+'api/shutdown',{method:'POST',headers:{'Content-Type':'application/json','X-FakeLoc':token},body:'{}'}).catch(()=>{})
 else svc.kill()
 if(path.dirname(folder)===os.tmpdir()&&path.basename(folder).startsWith('FakeLoc-Idle-'))fs.rmSync(folder,{recursive:true,force:true,maxRetries:3})
})


