const $=id=>document.getElementById(id)
const esc=v=>String(v??'').replaceAll('&','&amp;').replaceAll('<','&lt;').replaceAll('>','&gt;')
const colors=['#252337','#e44149','#f79e22','#ffdc39','#18a96d','#378be8','#9257de','#fa79b3','#ffffff']
const faces=['🐱','🐶','🐸','🐰','🐼','🐵','🐯','🐨']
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
  (resume?'已加入':'房主 '+esc(x.host)+' · '+x.count+'/8 人')+'</small></div><button data-code="'+x.code+'" '+
  (!resume&&x.count>=8?'disabled':'')+'>'+(resume?'返回房间':x.count>=8?'已满':'加入')+'</button></div>').join('')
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
 }catch(e){
  message(e)
  if(!current||e.message.includes('失效'))showLobby()
 }finally{pending=false;if(!current)refresh()}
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
function draw(canvas,lines){
 const ctx=canvas.getContext('2d')
 ctx.clearRect(0,0,800,480)
 for(const line of lines||[])paint(ctx,line,2)
}
function paint(ctx,line,start){
 ctx.lineJoin=ctx.lineCap='round'
 ctx.strokeStyle=colors[line[0]];ctx.lineWidth=line[1]
 ctx.beginPath();ctx.moveTo(line[start],line[start+1])
 if(line.length===4)ctx.lineTo(line[2]+.01,line[3])
 for(let i=start+2;i<line.length;i+=2)ctx.lineTo(line[i],line[i+1])
 ctx.stroke()
}
function board(id){return '<canvas width="800" height="480" id="'+id+'"></canvas>'}
function drawing(){
 const canvas=$('board'),ctx=canvas.getContext('2d'),lines=[],redo=[]
 let pointer=null,color=0,width=9,used=0
 $('palette').innerHTML=colors.map((c,i)=>'<button aria-label="'+['黑','红','橙','黄','绿','蓝','紫','粉','橡皮擦'][i]+'" style="background:'+c+'" data-color="'+i+'">'+(i===8?'擦':'')+'</button>').join('')
 function highlight(){
  for(const b of $('palette').children)b.setAttribute('aria-pressed',+b.dataset.color===color)
  for(const b of $('tools').querySelectorAll('[data-size]'))b.setAttribute('aria-pressed',+b.dataset.size===width)
 }
 $('palette').onclick=e=>{if(e.target.dataset.color!=null){color=+e.target.dataset.color;highlight()}}
 $('tools').onclick=e=>{
  if(pointer!==null)return
  if(e.target.dataset.size){width=+e.target.dataset.size;highlight()}
  if(e.target.id==='undo'&&lines.length)redo.push(lines.pop())
  if(e.target.id==='redo'&&redo.length)lines.push(redo.pop())
  if(e.target.id==='clear'&&lines.length&&confirm('清空这幅画？')){lines.length=redo.length=0}
  used=lines.reduce((s,x)=>s+x.length,0);draw(canvas,lines)
 }
 highlight()
 function point(e){
  const r=canvas.getBoundingClientRect()
  return [Math.max(0,Math.min(800,Math.round((e.clientX-r.left)*800/r.width))),
          Math.max(0,Math.min(480,Math.round((e.clientY-r.top)*480/r.height)))]
 }
 canvas.onpointerdown=e=>{
  if(pointer!==null||e.button!==0)return
  if(used>5996||lines.length>=300){$('hint').textContent='画板已满，请撤销或提交';return}
  pointer=e.pointerId;canvas.setPointerCapture(pointer)
  redo.length=0
  lines.push([color,color===8?32:width,...point(e)]);used+=4
  paint(ctx,lines.at(-1),2)
 }
 canvas.onpointermove=e=>{
  if(e.pointerId!==pointer)return
  if(used>=6000){$('hint').textContent='画板已满，请撤销或提交';return}
  const line=lines.at(-1),[x,y]=point(e)
  if(Math.hypot(x-line.at(-2),y-line.at(-1))<3)return
  line.push(x,y);used+=2
  paint(ctx,line,line.length-4)
 }
 canvas.onpointerup=canvas.onpointercancel=canvas.onlostpointercapture=e=>{if(e.pointerId===pointer)pointer=null}
 $('submitArt').onclick=()=>{
  if(!lines.some(line=>line[0]!==8)){$('hint').textContent='请先画出内容';return}
  act('submit',{value:lines})
 }
}
function waiting(s){
 const mine=s.players[s.me],ready=s.players.length>=3&&s.players.every((p,i)=>p.online&&(i===s.me||p.ready))
 return '<div class="hero"><h2>'+esc(s.title)+'</h2><div class="row"><b>房号 '+s.code+' · '+(s.public?'公共房':'私人房')+'</b><button id="invite">邀请好友</button></div></div>'+
 '<div class="box"><div class="row"><b>玩家 '+s.players.length+'/8</b><small>至少 3 人开局</small></div><div class="seats">'+
 faces.map((x,i)=>{
  const p=s.players[i]
  return '<div class="seat '+(p?'active':'')+(i===s.me?' mine':'')+'"><span>'+(p?x:'＋')+'</span>'+
   (p?esc(p.nick)+'<small>'+(!p.online?'离线':i===s.hostIndex?'房主':p.ready?'已准备':'未准备')+'</small>':'空位')+'</div>'
 }).join('')+'</div><p>每人一题 · 每棒画图 90 秒或猜词 30 秒 · 全员交卷后传递</p>'+
 '<button id="start" class="primary" '+(s.host&&!ready?'disabled':'')+'>'+(s.host?ready?'开始接龙':'等待玩家准备':mine.ready?'取消准备':'准备')+'</button></div>'
}
function turn(s){
 if(s.submitted)return '<div class="hero center"><h2>已交卷 ✓</h2><p>等其他玩家完成后，自动传给下一棒。</p></div>'
 if(s.phase==='draw')return '<div class="center"><small>请画出这个词</small><h2>'+esc(s.prompt||'上一棒留空，自由创作')+'</h2></div>'+
  board('board')+'<div class="palette" id="palette"></div><div class="tools" id="tools"><button data-size="4">细</button><button data-size="9">中</button><button data-size="18">粗</button><button id="undo">撤销</button><button id="redo">重做</button><button id="clear">清空</button></div><small id="hint"></small><button class="primary" id="submitArt">交画给下一棒</button>'
 return '<h2>这幅画画的是什么？</h2>'+(s.prompt?board('guessBoard'):'<p>上一棒超时，画纸空白。试试自由联想！</p>')+
  '<form id="guessForm"><input id="guess" required maxlength="32" autocomplete="off" placeholder="写下你猜到的词"><button class="primary">提交猜词</button></form>'
}
