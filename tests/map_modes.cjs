// Local service in preview mode. Intercept every third-party tile and search request.
const path=require('path'),cp=require('child_process'),os=require('os'),fs=require('fs'),assert=require('assert/strict');
const {chromium}=require('playwright');
const root=path.resolve(process.argv[2]||'product');
const tmp=fs.mkdtempSync(path.join(os.tmpdir(),'FL-maptest-'));
const svc=cp.spawn(path.join(root,'python/python.exe'),['-B','-u',path.join(root,'app/fakelocd.py'),'--port','0'],{cwd:root,env:{...process.env,LOCALAPPDATA:tmp,USBMUXD_SOCKET_ADDRESS:'127.0.0.1:0',PYMOBILEDEVICE3_USBMUX:'127.0.0.1:0'},windowsHide:true});
let token='',url,br;
(async()=>{
 url=await new Promise((ok,bad)=>{svc.stdout.on('data',d=>{const m=d.toString().match(/http:\/\/127\.0\.0\.1:\d+\//);if(m)ok(m[0])});svc.once('exit',bad)});
 br=await chromium.launch({executablePath:process.env.EDGE_PATH||path.join(process.env["ProgramFiles(x86)"],'Microsoft/Edge/Application/msedge.exe'),headless:true});
 const p=await br.newPage({viewport:{width:1280,height:800},locale:'zh-CN'});
 p.setDefaultTimeout(6000);
 let gd=0,osm=0,fail=false,search=0;const errors=[];
 p.on('pageerror',e=>{errors.push(e.message);console.error(e.message)});
 await p.route('**/*',async r=>{
   const req=r.request(),u=req.url();
   if(u.startsWith(url+'api/search?')){
     search++;return r.fulfill({json:[{name:'本地搜索样例',lat:31.230416,lng:121.473701}]})
   }
   if(u.startsWith(url)){
    if(req.method()==='POST'&&!['list','route','set','start','mode','clear','stop','idle','mobile_status','remember'].includes(req.postDataJSON().action))return r.abort();
    return r.continue()
   }
   if(u.includes('is.autonavi.com'))gd++;
   else if(u.includes('tile.openstreetmap.org'))osm++;
   else return r.abort();
   if(fail)return r.abort();
   return r.fulfill({body:Buffer.from('iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAQAAAC1HAwCAAAAC0lEQVR42mNk+A8AAQUBAScY42YAAAAASUVORK5CYII=','base64'),contentType:'image/png'})
 });
 await p.goto(url);token=await p.locator('meta[name=fakeloc-session]').getAttribute('content');
 await p.waitForFunction(()=>typeof state!=='undefined'&&state.preview&&pts.length===8);
 assert.equal(gd+osm+search,0);
 await p.screenshot({path:'desktop.png'})
 await p.click('#idle',{force:true});await p.waitForFunction(()=>state.auto_idle===false)
 await p.reload();await p.waitForFunction(()=>state.preview&&state.auto_idle===false&&pts.length===8)
 assert(!await p.isChecked('#idle'))
 await p.click('#idle',{force:true});await p.waitForFunction(()=>state.auto_idle===true)
 await p.click('#mobile');await p.getByText('手机端 · 路线工作台',{exact:true}).waitFor()
 await p.click('#close')
 console.log("PASS switch disabled, reload, re-enable and mobile view")
 const button=t=>p.getByRole('button',{name:t,exact:true}).first().click();
 async function layer(name){await p.click('#layers');await button(name)}
 await layer('高德地图 · GCJ-02');await p.waitForTimeout(400);assert(gd>0);
 assert(await p.evaluate(()=>{let a=pts[0],b=gcj2wgs(...project(a));return hav(...a,...b)<1}));
 assert(await p.evaluate(()=>[[37.5665,126.978],[34.6937,135.5023],[47.9184,106.9177],[35.676,139.65]].every(pt=>hav(...pt,...project(pt))===0)&&hav(...pts[0],...project(pts[0]))>100))
 console.log("PASS automated region selection for Seoul, Osaka, Ulaanbaatar, Tokyo and Shanghai")
 await layer('OpenStreetMap · WGS-84');await p.waitForTimeout(400);assert(osm>0);
 assert(await p.evaluate(()=>source==='osm'&&project(pts[0])[0]===pts[0][0]));
 console.log('PASS map layer switch and coordinate round-trip with intercepted tiles');
 fail=true;await p.evaluate(()=>map.setView([39.904,116.4],14,{animate:false}));
 await p.waitForFunction(()=>source==='grid');
 await layer('高德地图 · GCJ-02');await p.waitForFunction(()=>source==='grid');
 console.log('PASS local grid fallback on tile failure');
 await p.fill('#query','测试地名');await p.press('#query','Enter');await p.locator('#modal[open]').waitFor();
 assert.equal(search,0);
 await button('允许搜索');await button('本地搜索样例');await p.waitForFunction(()=>state.preview&&state.lat===31.230416);assert.equal(search,1);
 console.log('PASS search confirmation and local fixture result, no remote traffic');
 await p.click('#play');await p.waitForFunction(()=>state.playing);
 await button('骑行');await p.waitForFunction(()=>state.speed_kmh===20&&state.mode==='cycling');
 await button('驾车');await p.waitForFunction(()=>state.speed_kmh===50&&state.mode==='driving');
 await p.click('#recover');await p.waitForFunction(()=>state.lat==null&&!state.playing);
 assert.deepEqual(errors,[]);
 console.log('PASS in-play cycling and driving presets, preview recovery');
})().catch(e=>{console.error(e);process.exitCode=1}).finally(async()=>{
 if(br)await br.close();
 if(url)await fetch(url+'api/shutdown',{method:'POST',headers:{'Content-Type':'application/json','X-FakeLoc':token},body:'{}'}).catch(()=>{});
 if(!url)svc.kill();
 if(path.dirname(tmp)===os.tmpdir()&&path.basename(tmp).startsWith('FL-maptest-'))fs.rmSync(tmp,{recursive:true,force:true,maxRetries:3})
});
