const $=id=>document.getElementById(id)
const esc=v=>String(v).replaceAll('&','&amp;').replaceAll('<','&lt;').replaceAll('>','&gt;')
const roomGame='bluff'
const roomPayload=data=>data
const picked=new Set()
function exitGameView(){picked.clear()}
const range=n=>Array.from({length:n},(_,i)=>i)
function action(key,label,off=false,style='gold'){
 return `<button data-act="${key}" class="${style}" ${off?'disabled':''}>${label}</button>`
}
const ranks='JQKA'
function face(c){
 if(c==null)return '<i class="paper back">?</i>'
 const joker=c>=16,rank=joker?(c===16?'小王':'大王'):ranks[c>>2]
 return '<i class="paper '+(c===17||(!joker&&[1,2].includes(c%4))?'red':'')+'"><b>'+rank+'</b><strong>'+(joker?'★':'♠♥♦♣'[c%4])+'</strong><b>'+rank+'</b></i>'
}
function seats(s){
 return '<div class="roster">'+s.players.map(p=>{
  const waiting=s.phase==='wait',active=s.phase==='play'&&p.id===s.turn
  return '<div class="player '+(active?'active':p.id===s.me?'self':'')+'">'+(waiting?'':'<div class="balloon">'+(p.place>1?'×':'&#127880;')+'</div>')+'<b>'+faces[p.seat]+esc(p.nick)+(p.id===s.me?' · 我':'')+'</b><small>'+
   (p.place>1?'淘汰 · 观战':!p.online?'离线':waiting?(p.id===s.owner?'房主':p.ready?'已准备':'未准备'):active?(s.count?'判断中':'出牌中'):'余 '+p.left+' 张')+'</small>'+
   (waiting?'':'<strong>'+p.shots+' / 6 次</strong>')+'</div>'
 }).join('')+'</div>'
}
function waiting(s,me){
 const ready=s.players.length>1&&s.players.every(p=>p===me||p.ready&&p.online)
 return '<div class="settings">气球淘汰赛 · 每人一个六格转轮</div><div class="row"><b>玩家 '+s.players.length+'/4</b><button onclick="showFriends()">邀请好友</button></div>'+seats(s)+
 (s.host?action('start',ready?'开始游戏':'等待玩家准备',!ready,'primary'):action('ready',me.ready?'取消准备':'准备',false,'primary'))
}
function wheel(shots){
 return '<span class="wheel">'+range(6).map(i=>'<i class="'+(i<shots?'spent':'')+'" style="--i:'+i+'"></i>').join('')+'</span>'
}
function shot(p){
 const launcher='<svg viewBox="0 0 80 70" width="72" stroke="#252337" stroke-width="3" stroke-linejoin="round"><path fill="#ffb944" d="M10 26h27l21-15 9 13-26 19H28L18 61 5 54l13-19Z"/><path fill="#eb6463" d="M52 13l10-7 12 17-10 6Z"/><circle cx="30" cy="32" r="12" fill="#99e6de"/><g fill="#302448" stroke="none"><circle cx="30" cy="25" r="2.6"/><circle cx="36" cy="29" r="2.6"/><circle cx="36" cy="35" r="2.6"/><circle cx="30" cy="39" r="2.6"/><circle cx="24" cy="35" r="2.6"/><circle cx="24" cy="29" r="2.6"/></g></svg>'
 return '<div class="shot '+(p.popped?'pop':'safe')+'"><div class="scene">'+launcher+'<i></i><b>&#127880;</b><strong>'+(p.popped?'&#128165;':'')+'</strong></div>'+
 '<div>'+esc(p.nick)+' · 第 '+p.shots+' 次<br><b class="outcome">'+(p.popped?'气球爆了！淘汰':'空响，安全！')+'</b></div>'+wheel(p.shots)+'</div>'
}
function table(s){
 const live=s.phase==='play',mine=live&&s.turn===s.me,put=mine&&!s.count
 const target=ranks[s.target],turn=s.players.find(p=>p.id===s.turn)
 const center=s.count?'<div>'+esc(s.by)+' 声称出了 '+s.count+' 张 '+target+'</div><div class="cards '+(s.shown.length?'flipped':'')+'">'+range(s.count).map(i=>face(s.shown[i])).join('')+'</div>':
 '<div class="empty">暗出 1–3 张牌<br>大小王可代替 '+target+'</div>'
 let html='<div class="row"><b>第 '+s.round+' 轮</b><b id="clock">'+(s.seconds==null?'本轮结束':s.seconds+' 秒')+'</b></div>'+
 '<div class="table"><div class="badge">本轮点数　<b>'+target+'</b></div>'+center+'</div>'+
 (s.notice?'<div class="notice" role="status">'+esc(s.notice)+'</div>':'')
 if(s.penalty)html+=shot(s.penalty)
 if(s.phase==='done'){
  html+='<h2>谁是唬牌王 · 最终排名</h2>'+s.ranking.map(p=>'<div class="rank"><b>'+p.place+'　'+esc(p.nick)+'</b><small>受罚 '+p.shots+' 次</small><b>'+(p.place===1?'冠军':'淘汰')+'</b></div>').join('')
  return html+(s.host?action('again','再来一局',false,'primary'):'<p>等待房主继续</p>')
 }
 if(!live)return html+'<div class="prompt">'+(s.redeal?'即将重新发牌':'即将继续')+'</div>'+seats(s)
 if(s.players.find(p=>p.id===s.me).place>1)return html+'<div class="prompt">你的气球已爆 · 观战中</div>'+seats(s)
 html+='<div class="prompt">'+(mine?s.count?'你相信这手牌吗？':'轮到你了，选择手牌':esc(turn.nick)+(s.count?' 正在判断':' 正在选牌'))+'</div>'
 html+='<div class="cards hand">'+s.hand.map((c,i)=>'<button data-i="'+i+'" aria-pressed="'+picked.has(i)+'" '+(put?'':'disabled')+'>'+face(c)+'</button>').join('')+'</div>'
 if(put)html+=action('put','暗出 '+picked.size+' 张 '+target,!picked.size,'primary')
 else if(mine)html+='<div class="choices">'+action('accept','相信',false,'mint')+action('challenge','质疑 · 翻牌',false,'coral')+'</div>'
 if(s.round===1&&!s.notice&&!s.count&&s.players.every(p=>p.left===5))html+='<div class="arming">'+wheel(0)+' 转轮已随机就位</div>'
 return html+seats(s)
}
function display(s){
 const old=current
 current=s
 if(old?.stamp===s.stamp&&JSON.stringify({...old,seconds:0})===JSON.stringify({...s,seconds:0})){
  if($('clock')&&s.seconds!=null)$('clock').textContent=s.seconds+' 秒'
  return
 }
 if(old?.stamp!==s.stamp)picked.clear()
 $('playerPanel').hidden=$('playerLobby').hidden=true
 $('play').hidden=false
 $('play').innerHTML='<div class="row title"><b>'+esc(s.title)+'</b><small>房号 '+s.code+'</small></div>'+
 (s.phase==='wait'?waiting(s,s.players.find(p=>p.id===s.me)):table(s))+
 '<div class="foot">'+action('leave','离开房间',false,'')+'</div>'
}

$('play').onclick=e=>{
 const b=e.target.closest('button')
 if(!b||b.disabled||pending)return
 if(b.dataset.i!=null){
  const i=+b.dataset.i
  if(picked.has(i))picked.delete(i)
  else if(picked.size<3)picked.add(i)
  else return message(Error('最多选三张牌'))
  $('msg').textContent=''
  b.setAttribute('aria-pressed',String(picked.has(i)))
  const send=$('play').querySelector('[data-act=put]')
  send.disabled=!picked.size
  send.textContent='暗出 '+picked.size+' 张 '+ranks[current.target]
  return
 }
 const a=b.dataset.act
 if(a==='leave'&&!['wait','done'].includes(current.phase)&&!confirm('暂离后将保留座位，超时自动行动。确定离开？'))return
 if(a)act(a,a==='put'?{indices:[...picked]}:{})
}
