const path=require('path'),{pathToFileURL}=require('url'),{chromium}=require('playwright'),assert=require('assert/strict')
;(async()=>{
const b=await chromium.launch({executablePath:path.join(process.env['ProgramFiles(x86)'],'Microsoft/Edge/Application/msedge.exe')})
try{
 const p=await b.newPage()
 await p.goto(pathToFileURL(path.resolve('output/pdf/FakeLoc-Guide.html')).href)
 await p.emulateMedia({media:'print'})
 console.log('heights',await p.evaluate(()=>[...document.querySelectorAll('article')].map(n=>Math.round(n.getBoundingClientRect().height))))
 await p.pdf({path:'output/pdf/FakeLoc-Guide.pdf',preferCSSPageSize:true,printBackground:true,tagged:true,outline:true})
 await p.emulateMedia({media:'screen'})
 for(let width of [320,375,430,760,980]){
  await p.setViewportSize({width,height:850})
  assert(await p.evaluate(()=>[...document.images].every(i=>i.naturalWidth)&&[...document.links].every(a=>!a.hash||document.getElementById(a.hash.slice(1)))&&document.body.scrollWidth<=innerWidth),'viewport '+width)
 }
 console.log('PASS manual assets, navigation and mobile layout')
}finally{await b.close()}
})().catch(e=>{console.error(e);process.exitCode=1})
