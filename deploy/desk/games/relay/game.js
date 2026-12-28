const $=id=>document.getElementById(id)
const esc=v=>String(v??'').replaceAll('&','&amp;').replaceAll('<','&lt;').replaceAll('>','&gt;')
const faces=['🐱','🐶','🐸','🐰','🐼','🐵','🐯','🐨','🦊','🦁','🐮','🐧']
let current=null,profile=null,pending=false,polling=false,generation=0,nextBadge=0
function friendContext(){
 return {session:current?{code:current.code,game:'relay'}:null,enterRoom(action,room){
  if(room.game==='relay')return act('join',{code:room.code})
  sessionStorage.setItem('party.follow',JSON.stringify({game:room.game,code:room.code,action,time:Date.now()}))
  location.assign('/?game=draw')
 }}
}
async function api(a,data={}){
 const r=await (await fetch('/game',{method:'POST',headers:{'Content-Type':'application/json'},
  body:JSON.stringify({game:'relay',a,...data}),signal:AbortSignal.timeout(9000)})).json()
 if(r.error){
  if(r.error.includes('登录已失效')){sessionStorage.removeItem('relay.room');location.reload()}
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
 const seq=++generation,type=$('type').value
 $('listLabel').textContent=type==='public'?'公共房':'好友所在的私人房'
 try{
  const r=await api('account',{action:'lobby',type})
  if(seq!==generation||current||$('playerLobby').hidden)return
  $('resume').innerHTML=roomCards(r.rooms,true)
  $('list').innerHTML=roomCards(r[type].filter(x=>!r.rooms.some(y=>x.code===y.code)),false)||'<p>暂无其他房间，创建一间邀请好友吧。</p>'
  if(Date.now()>nextBadge){
   nextBadge=Date.now()+12000
   friendRequest('list',{badgeOnly:true}).then(count=>friendBadge($('friendButton'),count)).catch(()=>{})
  }
 }catch(e){if(seq===generation)message(e)}
}
function showLobby(){
 $('relaySettings')?.close()
 generation++;current=null
 sessionStorage.removeItem('relay.room')
 $('play').replaceChildren()
 $('play').dataset.last=''
 $('play').hidden=true
 $('playerPanel').hidden=$('playerLobby').hidden=false
 refresh()
}
async function act(a,data={}){
 if(pending||!profile)return
 pending=true
 const seq=++generation
 $('msg').textContent=''
 try{
  const s=await api(a,{code:current?.code,known:current?.stamp,stamp:current?.stamp,...data})
  if(seq!==generation)return
  if(a==='leave'){showLobby();return}
  sessionStorage.setItem('relay.room',s.code)
  display(s)
  if(a==='settings')$('relaySettings')?.close()
 }catch(e){
  if(a==='settings'&&$('relaySettings'))$('settingsError').textContent=e.message
  else message(e)
  if(!current||e.message.includes('失效'))showLobby()
 }finally{pending=false;if($('saveRelay'))$('saveRelay').disabled=false;if(!current)refresh()}
}
async function poll(){
 if(document.hidden||polling||pending||!current)return
 const seq=generation
 polling=true
 try{
  const s=await api('poll',{code:current.code,known:current.stamp})
  if(seq===generation){
   if($('msg').dataset.retry){$('msg').textContent='';delete $('msg').dataset.retry}
   display(s)
  }
 }catch(e){
  if(seq===generation){
   if(e.message.includes('失效'))showLobby()
   $('msg').dataset.retry='1'
   message(e)
  }
 }finally{polling=false}
}
function openRelay(user){
 profile=user
 let follow
 try{follow=JSON.parse(sessionStorage.getItem('party.follow'))}catch{}
 if(follow?.game==='relay'){
  sessionStorage.removeItem('party.follow')
  if(Date.now()-follow.time<60000)return act('join',{code:follow.code})
 }
 const code=sessionStorage.getItem('relay.room')
 if(code&&user.rooms.some(r=>r.game==='relay'&&r.code===code))return act('join',{code})
 showLobby()
}
function waiting(s){
 const mine=s.players[s.me],ready=s.players.length>=3&&s.players.every((p,i)=>p.online&&(i===s.me||p.ready))
 return '<div class="hero"><h2>'+esc(s.title)+'</h2><div class="row"><b>房号 '+s.code+' · '+(s.public?'公共房':'私人房')+'</b><button id="invite">邀请好友</button></div></div>'+
 '<div class="box"><div class="row"><b>玩家 '+s.players.length+'/'+faces.length+'</b><small>至少 3 人开局</small></div><div class="seats">'+
 faces.map((x,i)=>{
  const p=s.players[i]
  return '<div class="seat '+(p?'active':'')+(i===s.me?' mine':'')+'"><span>'+(p?x:'＋')+'</span>'+
   (p?esc(p.nick)+'<small>'+(!p.online?'离线':i===s.hostIndex?'房主':p.ready?'已准备':'未准备')+'</small>':'空位')+'</div>'
 }).join('')+'</div>'+roomSummary(s)+
 '<button id="start" class="primary" '+(s.host&&!ready?'disabled':'')+'>'+(s.host?ready?'开始接龙':'等待玩家准备':mine.ready?'取消准备':'准备')+'</button></div>'
}
function turn(s){
 if(s.phase==='draw')return '<div class="center"><small>请画出这个词</small><h2>'+esc(s.prompt||'上一棒留空，自由创作')+'</h2></div>'+
  board('board')+toolbarMarkup()+'<button class="primary" id="submitArt">交画给下一棒</button>'
 return '<h2>这幅画画的是什么？</h2><div class="center" id="guessHint" aria-live="polite"></div>'+(s.prompt?board('guessBoard'):'<p>上一棒超时，画纸空白。试试自由联想！</p>')+
  '<form id="guessForm"><input id="guess" required maxlength="32" autocomplete="off" placeholder="写下你猜到的词"><button class="primary">提交猜词</button></form>'
}
