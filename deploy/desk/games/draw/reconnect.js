let failures=0,retryAt=0,last=0,inflight=null,hideConnection
const connection=document.createElement('div')
connection.setAttribute('role','status')
connection.style.cssText='position:fixed;top:10px;left:50%;transform:translateX(-50%);z-index:1000;background:#242333;color:white;border-radius:18px;padding:9px 14px;font-size:14px;text-align:center;width:max-content;max-width:95vw'
connection.hidden=true
document.body.appendChild(connection)
function resetConnection(restored=false){
 clearTimeout(hideConnection)
 failures=retryAt=0
 A.inert=false
 connection.hidden=!restored
 if(restored){
  connection.textContent='已重新连接，房间已同步'
  hideConnection=setTimeout(()=>connection.hidden=true,2200)
 }
}
function disconnected(){
 if(!session)return
 clearTimeout(hideConnection)
 const delay=Math.min(8,2**Math.min(failures++,3))
 retryAt=Date.now()+delay*1000
 queue=[];rev=-1;offset=0;active=null;points=[];selection=null
 A.inert=true
 connection.hidden=false
 connection.textContent='连接中断 · '+delay+' 秒后自动重连'
 if(sock)retryVoice()
}
function resumeRoom(){
 if(!session)return
 retryAt=0
 if(!busy)pump()
}
window.addEventListener('online',resumeRoom)
window.addEventListener('pageshow',e=>{if(e.persisted)resumeRoom()})
document.addEventListener('visibilitychange',()=>{if(!document.hidden)resumeRoom()})
window.addEventListener('offline',()=>{
 if(!session)return
 if(inflight)inflight.abort()
 else disconnected()
})
function send(a,data={}){
 if(failures)return
 queue.push({a,turn:state?.turn,cycle:state?.cycle,...data})
 pump()
}
async function pump(){
 if(busy||(!session&&!queue.length)||Date.now()<retryAt)return
 busy=true
 const q=queue.shift()||{a:'poll'},controller=inflight=new AbortController()
 const timeout=setTimeout(()=>controller.abort(),6000)
 if(failures)connection.textContent='正在重新连接房间…'
 try{
  let s
  try{
   const response=await fetch('/game',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({...session,...q,rev,offset,requestArt:true,seenArt:recap?.id}),signal:controller.signal})
   if(!response.ok)throw Error('HTTP '+response.status)
   s=await response.json()
   if(!s.error&&q.a!=='leave'&&(!s.code||!s.key||!Array.isArray(s.players)))throw Error('invalid room')
  }catch(e){
   if(q.a==='room_title'||queue.some(x=>x.a==='room_title'))$('roomEditor')?.finish('连接中断，请重连后核对房间名')
   if(q.a==='leave'||queue.some(x=>x.a==='leave')){location.hash='';home()}
   else if(session)disconnected()
   else{
    if(q.a==='resume')home()
    $('msg').textContent='未能连接服务器，请检查网络后重试'
   }
   return
  }
  if($('config').open)$('settingError').textContent=s.error||''
  if(q.a==='room_title')$('roomEditor')?.finish(s.error||(s.title!==q.title?'房间名未更新，请重试':''))
  if(s.error){
   if(q.a==='ink'){rev=-1;offset=0;active=null;points=[]}
   if(s.error.includes('过期')){queue=[];rev=-1;offset=0}
   if(s.error.includes('失效')||q.a==='poll'||q.a==='resume')home()
   $('msg').textContent=s.error
   return
  }
  if(q.a==='leave'){location.hash='';home();return}
  if(failures||q.a!=='poll'||$('msg').textContent.includes('过期'))$('msg').textContent=''
  session={code:s.code,key:s.key}
  sessionStorage.party=JSON.stringify(session)
  state=s
  if(s.watching)renderWatch(s);else{render(s);voiceView(s)}
  bulletView(s)
  if(failures)resetConnection(true)
 }finally{
  clearTimeout(timeout);last=Date.now();inflight=null;busy=false
  if(queue.length)pump()
 }
}
if(!session)home();else pump()
setInterval(()=>{
 if(!busy&&session&&Date.now()-last>(state?.phase==='play'?160:800))pump()
},80)
