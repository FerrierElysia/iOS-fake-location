const fs=require('fs'),path=require('path'),os=require('os'),cp=require('child_process'),assert=require('assert/strict');
const {chromium}=require('playwright');
const root=path.resolve(process.argv[2]||'product');
const tmp=fs.mkdtempSync(path.join(os.tmpdir(),'FakeLocUI-'));
const svc=cp.spawn(path.join(root,'python/python.exe'),['-B','-u',path.join(root,'app/fakelocd.py'),'--port','0','--offline'],{cwd:root,env:{...process.env,LOCALAPPDATA:tmp},windowsHide:true});
svc.stderr.pipe(process.stderr);
let token='',url,br,total=0,issues=[];
const delay=n=>new Promise(r=>setTimeout(r,n));
async function run(){
 url=await new Promise((ok,bad)=>{svc.stdout.on('data',d=>{const m=d.toString().match(/http:\/\/127\.0\.0\.1:\d+\//);if(m)ok(m[0])});svc.once('exit',bad)});
 br=await chromium.launch({executablePath:process.env.EDGE_PATH||path.join(process.env["ProgramFiles(x86)"],'Microsoft/Edge/Application/msedge.exe'),headless:true});
 const page=await br.newPage({viewport:{width:1320,height:840},acceptDownloads:true,locale:'zh-CN'});
 page.setDefaultTimeout(5000);
 const q=s=>page.locator(s),click=s=>q(s).click(),text=s=>q(s).textContent(),btn=t=>page.getByRole('button',{name:t,exact:true}).first().click(),data=async()=>await(await fetch(url+'api/state?full=1',{headers:{'X-FakeLoc':token}})).json();
 function test(name,ok){assert.ok(ok,name);total++;console.log('PASS',name)}
 page.on('pageerror',e=>{issues.push(e.message);console.error('JS',e.message)});
 page.on('console',m=>{if(m.type()==='error')console.log('console',m.text().slice(0,140))});
 await page.route('**/*',r=>r.request().url().startsWith(url)||r.request().url().startsWith("blob:")?r.continue():r.abort());
 await page.goto(url);token=await q('meta[name=fakeloc-session]').getAttribute('content');await delay(900);
 async function shot(n){if(process.env.QA_SHOTS)await page.screenshot({path:n+'.png'})}
 await shot('main');console.log(await text('#title'),await text('#meta'));
 test('sample', (await text('#title')).includes('人民广场'));
 test('preview',(await data()).preview);
 for(const [width,height] of [[1366,768],[1024,600],[390,844],[320,680],[1320,840]]){
  await page.setViewportSize({width,height});await delay(180);
  const d=await page.evaluate(()=>({map:document.querySelector('#map').offsetWidth,scroll:document.querySelector('#rail').scrollWidth-document.querySelector('#rail').clientWidth,page:document.body.scrollWidth-innerWidth,restore:document.querySelector('#recover').getBoundingClientRect().right-innerWidth}));
  test('layout '+width,d.map>230&&d.scroll<=1&&d.page<=1&&d.restore<=0);
  if(width===390||width===1366)await shot('w'+width)
 }
 await click('#newRoute');await page.mouse.click(250,280);await page.mouse.click(410,360);await page.mouse.click(605,310);
 test('point clicks',(await text('#meta')).startsWith('3 '));
 await click('#undo');test('undo',(await text('#meta')).startsWith('2 '));
 await page.reload();await delay(650);test('draft recovery',(await text('#meta')).startsWith('2 '));
 await click('[data-tool=edit]');await page.mouse.click(350,299);test('insert',(await text('#meta')).startsWith('3 '));
 await click('#save');await q('#content input').fill('测试路线 A');await q('#content .primary').click();await page.waitForSelector('dialog',{state:'hidden'});
 test('save',(await text('#title')).includes('测试路线 A'));
 await click('#library');await delay(250);await shot('library');
 await btn('改名');await q('#content input').fill('测试路线 B');await btn('确定改名');await q('#content .item b').filter({hasText:'测试路线 B'}).first().waitFor({state:'visible'});
 test('rename',(await text('#content')).includes('测试路线 B'));await btn('删除');await q('#content .danger').click();
 await page.getByText(/历史记录 \(2\)/).waitFor();await q('#content .footer button').first().click();await btn('还原为新副本');
 await page.getByText(/已还原/).waitFor();test('restore copy',(await text('#content')).includes('测试路线 B'));
 await click('#close');await click('#newRoute');if(await q('dialog').isVisible())await btn('继续');
 const file=async(name,content)=>q('#file').setInputFiles({name,mimeType:'text/plain',buffer:Buffer.from(content)});
 await file('单次.json','\ufeff'+JSON.stringify({name:'单次测试',loop:false,points:[{lat:31,lng:121},{lat:31.001,lng:121}]}));
 await page.waitForFunction(()=>document.querySelector('#title').textContent.includes('单次测试'));
 test('load single+Unicode BOM',!await q('#loop').isChecked());
 await click('#play');await delay(600);
 await click('#reset');await delay(250);test('reset during newly started playback',(await data()).playing&&!await q('dialog').isVisible());
 let st=await data();test('single route',st.playing&&!st.loop&&st.total_m===111.2&&st.deterministic);
 await q('#speed').fill("15");await q('#speed').press('Tab');await delay(400);
 test('live speed',(await data()).speed_kmh===15);
 await click('.option #fixed');await delay(300);
 test('variable speed',!(await data()).deterministic);
 await click('#loop');await delay(300);test('live loop',(await data()).loop);
 await click('#play');await delay(300);test('pause',(await data()).paused);
 await click('#play');await delay(350);test('resume',(await data()).playing);
 await page.reload();await delay(900);test('reload retains points+settings',(await text('#meta')).includes('2 个点')&&await q('#speed').inputValue()==='15'&&await q('#loop').isChecked());
 await shot('playing');await click('#reset');await delay(200);test('reset',(await data()).distance_m<6);
 await click('#stop');await delay(500);test('stop',!(await data()).playing);
 await click('#newRoute');await page.mouse.click(220,240);await page.mouse.click(375,410);await page.mouse.click(511,420);
 await page.reload();await delay(650);
 test('stopped route cannot replace unsaved draft',(await text('#meta')).startsWith('3 ')&&(await text('#title')).includes('*'));
 await click('#library');await btn('载入');await btn('继续');await page.waitForFunction(()=>!document.querySelector('#title').textContent.includes('*'));
 await click('#library');await page.locator('#content .item').filter({hasText:'单次测试'}).locator('button').first().click();
 await page.waitForFunction(()=>document.querySelector('#title').textContent.includes('单次测试'));
 await click('#play');await delay(900);test('restart',(await data()).distance_m>0);
 await click('#recover');await delay(400);test('clear',(await data()).lat===null);
 const download=async f=>{let wait=page.waitForEvent('download');await f();const down=await wait;return fs.readFileSync(await down.path(),'utf8')};
 await click('#library');await btn('备份 ZIP');
 const archive=await download(()=>btn('导出备份'));test('archive download',archive.startsWith('PK')&&archive.includes('单次.json'));
 await click('#logs');let raw=await download(()=>btn('导出 JSON'));test('privacy',!raw.includes('单次测试')&&!raw.includes('"points"'));
 await click('#logs');await click('dialog input');raw=await download(()=>btn('导出 JSON'));
 test('session opt-in',JSON.parse(raw).session.points.length===2);
 await click('#logs');await btn('对比两份记录');
 await q('dialog input[type=file]').setInputFiles(['a.json','b.json'].map(name=>({name,mimeType:'application/json',buffer:Buffer.from(raw)})));
 await delay(220);test('session compare',(await text('#content')).includes('里程 0.0 m'));await click('#close');
 await file('练习.gpx','<gpx version="1.1"><trk><trkseg><trkpt lat="31" lon="121"/><trkpt lat="31.001" lon="121"/></trkseg></trk></gpx>');
 await page.waitForFunction(()=>document.querySelector('#title').textContent.includes('练习'));
 test('gpx import',(await text('#meta')).includes('2 个点'));await click('#export');
 let xml=await download(()=>btn('GPX'));test('gpx export',xml.includes('<trkpt'));
 await file('会话.json',raw);await delay(350);test('session replay',(await text('#title')).includes('单次测试'));
 await q('#lat').fill('31abc');await q('#lng').fill('121');await click('#sendPoint');await delay(200);
 test('strict coordinate input',(await data()).lat===null);
 await click('#presets');await btn('北京 · 天安门');await delay(350);test('preset in view',await page.evaluate(()=>map.getBounds().contains(project(activePos))));
 await click('#device');await page.getByText(/禁用 USB/).waitFor();test('diagnostics',(await text('#content')).includes('包内环境'));await click('#close');
 await click('#settings');await btn('版本管理');await page.getByText('检查本地安装包').waitFor();test('version',(await text('#content')).includes('2.1.1'));await click('#close');
 await click('[data-tool=set]');
 const snapshot=await data();
 let writes=0;
 page.on('request',req=>{if(req.url().endsWith('/api/action')&&req.postDataJSON()?.action==='set')writes++});
 const fakeSwitch=r=>r.fulfill({json:{...snapshot,preview:false,device_id:'fixture',device:'模拟测试机'}});
 await page.route('**/api/state*',fakeSwitch);
 await page.waitForFunction(()=>document.getElementById('deviceText').textContent.includes('模拟测试机'));
 test('external device switch resets map tool',await page.evaluate(()=>tool==='pan'&&!document.getElementById('mapHint').textContent.includes('设点')));
 await page.mouse.click(240,290);await delay(200);test('external device switch suppresses stale map click',writes===0);
 await q('#lat').fill('31.25');await click('#sendPoint');await delay(200);
 test('new target needs confirmation',(await text('#heading')).includes('确认当前设备')&&writes===0);
 await click('#close');await page.unroute('**/api/state*',fakeSwitch);await delay(1300);
 await page.route('**/api/state*',route=>route.abort());await delay(3150);
 test('lost link',!(await q('#alert').isHidden())&&(await text('#alert')).includes('失联'));
 test('no JS errors',issues.length===0);console.log('PASS TOTAL',total)
}
run().catch(e=>{console.error(e);process.exitCode=1}).finally(async()=>{
 if(br)await br.close();
 if(url)await fetch(url+'api/shutdown',{method:'POST',headers:{'Content-Type':'application/json','X-FakeLoc':token},body:'{}'}).catch(()=>{});
 if(!url)svc.kill();
 if(path.dirname(tmp)===os.tmpdir()&&path.basename(tmp).startsWith('FakeLocUI-'))fs.rmSync(tmp,{recursive:true,force:true,maxRetries:3})
});
