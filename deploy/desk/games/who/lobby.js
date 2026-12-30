const faces=['🐱','🐶','🐸','🐰','🐼','🐵','🐯','🐨']
let current=null,profile=null,pending=false,polling=false,requestId=0,nextBadge=0
function friendContext(){
 return {session:current?{code:current.code,game:'who'}:null,enterRoom(action,room){
  if(room.game==='who')return act('join',{code:room.code})
  sessionStorage.setItem('party.follow',JSON.stringify({game:room.game,code:room.code,action,time:Date.now()}))
  location.assign('/?game='+room.game)
 }}
}
async function api(a,data={}){
 if(current?.phase==='play'&&data.known===current.deal&&current.flipRev){
  data={...data,flipRev:current.flipRev,flips:current.flips}
 }
 const r=await (await fetch('/game',{method:'POST',headers:{'Content-Type':'application/json'},
  body:JSON.stringify({game:'who',a,...data}),signal:AbortSignal.timeout(9000)})).json()
 if(r.error){
  if(r.error.includes('登录已失效')){sessionStorage.removeItem('who.room');location.reload()}
  throw Error(r.error)
 }
 return r
}
function message(e){$('msg').textContent=e.message||'连接中断，正在重试'}
function roomCards(rows,resume){
 return rows.map(x=>'<div class="card row"><div><b>'+esc(x.title)+'</b><br><small>'+x.code+' · '+
  (resume?'已加入':'房主 '+esc(x.host)+' · '+x.count+'/'+faces.length+' 人')+'</small></div><button data-code="'+x.code+'" '+
  (!resume&&x.count>=faces.length?'disabled':'')+'>'+(resume?'返回房间':x.count>=faces.length?'已满':'加入')+'</button></div>').join('')
}
async function refresh(){
 if(!profile||pending||current||$('playerLobby').hidden||document.hidden)return
 const seq=++requestId,type=$('type').value
 $('listLabel').textContent=type==='public'?'公共房':'好友所在的私人房'
 try{
  const r=await api('account',{action:'lobby',type})
  if(seq!==requestId||current||$('playerLobby').hidden)return
  $('resume').innerHTML=roomCards(r.rooms,true)
  $('list').innerHTML=roomCards(r[type].filter(x=>!r.rooms.some(y=>x.code===y.code)),false)||'<p>暂无其他房间，创建一间邀请好友吧。</p>'
  if(Date.now()>nextBadge){
   nextBadge=Date.now()+12000
   friendRequest('list',{badgeOnly:true}).then(count=>friendBadge($('friendButton'),count)).catch(()=>{})
  }
 }catch(e){if(seq===requestId)message(e)}
}
function showLobby(){
 stopVoice();session=null;$('voicebar').hidden=true
 $('finish').hidden=true
 requestId++;current=null
 sessionStorage.removeItem('who.room')
 $('play').replaceChildren()
 $('play').dataset.last=''
 $('play').hidden=true
 $('playerPanel').hidden=$('playerLobby').hidden=false
 refresh()
}
async function act(a,data={}){
 if(pending||!profile)return
 pending=true
 const seq=++requestId
 $('msg').textContent=''
 try{
  const s=await api(a,{code:current?.code,known:current?.deal,stamp:current?.stamp,...data})
  if(seq!==requestId)return
  if(a==='leave'){showLobby();return}
  sessionStorage.setItem('who.room',s.code)
  display(s)
 }catch(e){
  message(e)
  if(!current||e.message.includes('失效'))showLobby()
 }finally{pending=false;if(!current)refresh()}
}
async function poll(){
 if(document.hidden||polling||pending||!current)return
 const seq=requestId
 polling=true
 try{
  const s=await api('poll',{code:current.code,known:current.deal})
  if(seq===requestId){
   if($('msg').dataset.retry){$('msg').textContent='';delete $('msg').dataset.retry}
   display(s)
  }
 }catch(e){
  if(seq===requestId){
   if(e.message.includes('失效'))showLobby()
   $('msg').dataset.retry='1'
   message(e)
  }
 }finally{polling=false}
}
function openWho(user){
 profile=user
 let follow
 try{follow=JSON.parse(sessionStorage.getItem('party.follow'))}catch{}
 if(follow?.game==='who'){
  sessionStorage.removeItem('party.follow')
  if(Date.now()-follow.time<60000)return act('join',{code:follow.code})
 }
 const code=sessionStorage.getItem('who.room')
 if(code&&user.rooms.some(r=>r.game==='who'&&r.code===code))return act('join',{code})
 showLobby()
}
$('type').onchange=()=>{$('list').replaceChildren();refresh()}
$('joinForm').onsubmit=e=>{e.preventDefault();act('join',{code:$('number').value})}
$('playerLobby').addEventListener('click',e=>{if(e.target.dataset.code)act('join',{code:e.target.dataset.code})})
playerPanel(openWho)
setInterval(poll,1000)
setInterval(refresh,5000)
document.addEventListener('visibilitychange',()=>current?poll():refresh())
