'use strict'
let activeLog=null
function record(was,s){
 if(s.playing&&!was.playing){
  activeLog={version:'3.0.0-beta8',session:{name:title,points:pts.map(p=>p.slice()),opts:{...opts},started:new Date().toISOString(),loop:opts.loop,speed_kmh:opts.speed,mode:['running','walking','cycling','driving'][opts.mode],preview:!!s.preview,jitter:opts.jitter,deterministic:opts.fixed},events:[],samples:[]}
 }
 if(!activeLog||!(s.playing||was.playing))return
 let {events,samples,session}=activeLog
 if(s.lastBackground?.seconds>0)activeLog.background={...s.lastBackground}
 if((s.total||0)>0){
  activeLog.summary={distance_m:+(s.travelled||0).toFixed(2),elapsed_s:+(s.elapsed||0).toFixed(2),total_m:+s.total.toFixed(2),laps:s.laps||0,finished:!!s.done,speed_kmh:opts.speed,mode:['running','walking','cycling','driving'][opts.mode],deterministic:opts.fixed,steps:Math.floor(s.steps||0)}
  if(good(s.point)&&s.elapsed!==was.elapsed){
   samples.push([new Date().toISOString(),...s.point,s.travelled||0,s.velocity||0])
   if(samples.length>10000)samples.shift()
  }
 }
 if(s.playing!==was.playing||s.paused!==was.paused||s.laps!==was.laps){
  events.push({time:new Date().toISOString(),event:!s.playing?s.done?'finish':'stop':s.paused?'pause':!was.playing?'start':was.paused?'resume':'lap'})
  if(events.length>500)events.shift()
 }
}
function summaryText(d){
 return km(d.distance_m)+' · '+duration(d.elapsed_s)+' · '+d.laps+' 圈 · '+(d.deterministic?'固定速度':'变速')
}
function journal(){
 $('include').checked=false;$('logExport').disabled=!activeLog?.summary
 $('report').textContent=activeLog?.summary?summaryText(activeLog.summary):'没有播放记录'
 $('diff').replaceChildren();openOnly('logs')
}
$('logExport').onclick=()=>{
 if(!activeLog?.summary)return
 const {version,session,summary,events,samples}=activeLog,precise=$('include').checked
 let obj={version,summary,events,session:{...session},generated:new Date().toISOString(),background:activeLog.background}
 if(!precise){delete obj.session.points;delete obj.session.name}
 else obj.samples=samples
 leave();exportTo(JSON.stringify(obj),'json')
}
$('compare').onclick=()=>$('logFiles').click()
$('logFiles').onchange=async()=>{
 let files=Array.from($('logFiles').files);$('logFiles').value=''
 try{
  if(files.length!==2||files.some(f=>f.size>12582912))throw Error()
  let logs=await Promise.all(files.map(async f=>JSON.parse(await f.text()).summary))
  if(logs.some(d=>!Number.isFinite(d?.distance_m)||!Number.isFinite(d.elapsed_s)))throw Error()
  let [a,b]=logs
  $('diff').replaceChildren(...logs.map((v,i)=>el('p',files[i].name+' · '+summaryText(v))),el('p','第二份减第一份 · '+(b.distance_m-a.distance_m).toFixed(1)+' m · '+(b.elapsed_s-a.elapsed_s).toFixed(1)+' 秒','tip'))
 }catch{warn('请一次选择两份有效的会话 JSON 文件')}
}
