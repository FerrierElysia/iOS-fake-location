const fs=require('fs'),path=require('path'),assert=require('node:assert/strict'),{pathToFileURL}=require('url'),{chromium}=require('playwright')
;(async()=>{const b=await chromium.launch({executablePath:path.join(process.env['ProgramFiles(x86)'],'Microsoft/Edge/Application/msedge.exe')})
try{
 const p=await b.newPage({viewport:{width:375,height:730},isMobile:true})
 await p.goto(pathToFileURL(path.resolve('release/FakeLoc-3-iPhone-Guide.html')).href)
 assert.ok(await p.evaluate(()=>document.images.length===10&&document.body.textContent.includes("后台持续运行")&&document.body.textContent.includes("30008")&&[...document.images].every(i=>i.naturalWidth>0)&&document.body.scrollWidth<=innerWidth&&document.querySelectorAll('table').length===2&&document.querySelectorAll('ol li').length===7 && document.querySelector('a[href*="6478942365"]')!==null))
 console.log('PASS offline guide at 375 px, embedded screenshots, 2 tables and 7 setup steps')
}finally{await b.close()}})()

