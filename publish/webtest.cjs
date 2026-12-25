const {chromium}=require('playwright'),http=require('node:http'),fs=require('node:fs'),path=require('node:path'),assert=require('node:assert/strict'),{createHash}=require('node:crypto')
const root=path.resolve('../发行包/3.0.0-Beta8')
const files=fs.readdirSync(root)
const checksum=f=>createHash('sha256').update(fs.readFileSync(f)).digest('hex')
const server=http.createServer((req,res)=>{
 const name=req.url==='/'?'index.html':decodeURIComponent(req.url.slice(1))
 if(!files.includes(name)){res.writeHead(404);res.end();return}
 const file=path.join(root,name)
 res.writeHead(200,{'Content-Type':name.endsWith('zip')?'application/zip':name.endsWith('pdf')?'application/pdf':'text/html; charset=utf-8','Content-Length':fs.statSync(file).size})
 fs.createReadStream(file).pipe(res)
})
;(async()=>{
 const b=await chromium.launch({executablePath:path.join(process.env['ProgramFiles(x86)'],'Microsoft/Edge/Application/msedge.exe')})
 try{
 await new Promise(done=>server.listen(0,'127.0.0.1',done))
 const url='http://127.0.0.1:'+server.address().port+'/'
 const p=await b.newPage({acceptDownloads:true})
 p.setDefaultTimeout(12000)
 const issues=[]
 p.on('pageerror',e=>issues.push(e.message))
 await p.goto(url)
 for(let width of [1280,760,390,320]){
  await p.setViewportSize({width,height:width>800?825:844})
  assert(await p.evaluate(()=>document.body.scrollWidth<=innerWidth&&[...document.images].every(i=>i.naturalWidth>0)))
  if(width===390||width===1280)await p.screenshot({path:'tmp/pdfs/site-'+width+'.png'})
 }
 const [d]=await Promise.all([p.waitForEvent('download'),p.click('#download')])
 const digest=checksum(await d.path())
 assert.equal(digest,checksum(path.join(root,d.suggestedFilename())))
 await p.click('details summary')
 assert.equal(digest,await p.locator('code').first().innerText())
 const pdf=await p.locator('nav a').last().getAttribute('href')
 const response=await p.request.get(url+pdf)
 assert.equal(checksum(path.resolve('output/pdf/FakeLoc-Guide.pdf')),createHash('sha256').update(await response.body()).digest('hex'))
 assert.deepEqual(issues,[])
 console.log('PASS desktop and mobile download page, loopback HTTP download + guide',d.suggestedFilename(),digest)
 }finally{await b.close();server.close()}
})().catch(e=>{console.error(e);process.exitCode=1})
