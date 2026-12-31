const $=id=>document.getElementById(id)
const esc=v=>String(v??'').replaceAll('&','&amp;').replaceAll('<','&lt;').replaceAll('>','&gt;')
function whoPic(icon){
 if(/^data:image\/(?:png|jpeg|webp|svg\+xml);base64,[a-zA-Z0-9+/=]+$/.test(icon))
  return '<img class="art" alt="" src="'+icon+'">'
 const crop=/^sprite:([\d.]+):([\d.]+):([a-zA-Z0-9+/=]+)$/.exec(icon)
 if(crop)return '<i class="pixelFace" style="background-image:url(data:image/png;base64,'+crop[3]+');background-position:'+crop[1]+'% '+crop[2]+'%"></i>'
 return esc(icon)
}
let session=null,state=null,failures=0,choosing=false
window.addEventListener('pagehide',()=>stopVoice())
function whoRanking(s,deck){
 const rows=s.ranking.map(p=>{
  const [art,name]=deck[p.card]
  const medal=['🥇','🥈','🥉'][p.place-1]
  return `<tr class="${p.id===s.me?'myRank':''}">
   <td aria-label="第${p.place}名">${medal||p.place}</td>
   <td>${esc(p.nick)}${p.id===s.me?'（我）':''}<small>${p.points?'✅ 猜对':p.guessed?'❌ 猜错':'未猜'}</small></td>
   <td><div>${art}</div>${name}</td><td><b>+${p.points}</b></td><td>${p.score}</td></tr>`
 }).join('')
 return `<section class="whoRanking"><h2>🏆 本局排行榜</h2>
  <p>${s.round} 轮 · ${s.ranking.length} 位玩家 · 同分并列</p>
  <table><thead><tr><th>名次</th><th>玩家</th><th>身份揭晓</th><th>本局</th><th>累计</th></tr></thead>
  <tbody>${rows}</tbody></table></section>`
}
function display(s){
 choosing=!!s.choosing&&s.me===s.turn
 if(session&&session.key!==s.me)stopVoice()
 if(s.deal&&!s.board&&current?.deal===s.deal)s.board=current.board
 if(!choosing&&s.phase==='play'&&current?.deal===s.deal&&current.flipRev>(s.flipRev||0)){
  s.flips=current.flips
  s.flipRev=current.flipRev
 }
 current=s
 session={key:s.me,code:s.code}
 const me=s.players.find(p=>p.id===s.me), active=s.players.find(p=>p.id===s.turn)
 const wait=s.phase==='wait',play=s.phase==='play',mine=active===me,deck=(s.board||[]).map(([name,img])=>[whoPic(img),esc(name)])
 $('playerPanel').hidden=$('playerLobby').hidden=true
 $('play').hidden=false
 voiceView({players:s.players.map(p=>[p.nick,null,null,p.seat]),voices:s.players.filter(p=>p.voice).length})
 $('finish').hidden=!(s.host&&play)
 const last=JSON.stringify({...s,left:0,board:null,choosing})
 if($('play').dataset.last===last){if($('seconds'))$('seconds').textContent=s.left+'s';return}
 $('play').dataset.last=last
 const people=s.players.map(p=>{
  const face=p.card==null?(wait?faces[p.seat]:'❓'):deck[p.card].join(' ')
  const badge=p===active?(s.choosing?['locking','🎯 猜题中']:['asking','🎙 发言中']):p.solved?['right','✓ 猜对']:p.guessed?['wrong','✕ 猜错']:null
  return `<div class="person ${p===active?'active':''}">${badge?`<b class="statusTag ${badge[0]}">${badge[1]}</b>`:'<b class="statusTag">等待</b>'}<strong>${face}</strong><span>${p===me?'我':esc(p.nick)}${p.voice?' 🎧':''}</span><small>${!p.online?'离线 · ':''} ${p.score}分</small></div>`
 }).join('')
 const selected=s.selected||s.decks.slice(s.deck,s.deck+1)
 const summary=selected.length===0?'暂无可用题库':selected.length===1?esc(selected[0]):selected.length===s.decks.length?'全部题库':selected.length+' 类题库'
 if($('packDialog').open&&(!wait||!s.host||current.code!==packCode))$('packDialog').close()
 let html=`<div class="row roomTitle"><b>${esc(s.title)}</b><small>房号 ${s.code}</small></div>`
 if(wait){
  const total=selected.reduce((sum,n)=>sum+s.sizes[n],0)
  const seats=Array.from({length:8},(_,i)=>{
   const p=s.players.find(p=>p.seat===i)
   if(!p)return '<button class="spot empty" onclick="showFriends()">＋<small>邀请好友</small></button>'
   return `<div class="spot ${p===me?'self':''}"><strong>${faces[i]}</strong><b>${esc(p.nick)}${p===me?' (我)':''}</b><small>${!p.online?'离线':p.id===s.owner?'👑 房主':p.ready?'✓ 已准备':'未准备'}${p.voice?' 🎧':''}</small></div>`
  }).join('')
  html+=`<div class="row"><b>房间玩家 · ${s.players.length}/8</b><button onclick="showFriends()">邀请好友</button></div>
   <div class="spots">${seats}</div>
   <div class="whoBank"><div class="row"><b>${summary}</b>${s.host?'<button data-act="settings">⚙ 房间设置</button>':'<small>房主设置</small>'}</div>
   ${selected.length>1&&selected.length<s.decks.length?'<p>'+selected.map(esc).join(' · ')+'</p>':''}
   <small>共 ${total} 张 · 本局最多 ${Math.min(32,total)} 张 · 每人 60 秒</small></div>`
 }else html+='<small>'+summary+'</small>'
 if(s.phase==='done')html+=whoRanking(s,deck)
 if(play)html+='<div class="people">'+people+'</div>'
 if(wait){
  const can=s.decks.length>0&&s.players.length>=2&&s.players.every(p=>p===me||p.ready&&p.online)
  html+=`<div class="row"><button data-act="leave">离开房间</button><button class="gold" data-act="${s.host?'start':'ready'}" ${s.host&&!can?'disabled':''}>${s.host?(can?'开始游戏':'等待玩家准备'):me.ready?'取消准备':'准备'}</button></div>`
 }else if(play){
  html+=`<div class="turn">${s.finalTurn?'<div class="finalTurn" role="status">⏳ 最后一次提问和猜题 · 跳过或超时即结算</div>':''}<div class="row"><b>第 ${s.round} 轮 · ${mine?'我':esc(active.nick)}${s.choosing?' 🎯 猜题中':' 🎙 发言中'}</b><b id="seconds">${s.left}s</b></div>
   <div class="row"><small class="${choosing?'guessTip':''}">${choosing?'点牌即提交，提交前可取消':s.choosing?'等待对方选牌':mine?(s.finalTurn?'请在倒计时内作答':'可多轮提问 · 仅猜一次'):me.guessed?'本局已猜过 · 请帮忙回答':'请用语音回答是或否'}</small>${choosing?'<button data-act="cancel">取消猜题</button>':mine?'<button data-act="pass">跳过</button><button class="gold" data-act="choose">猜题</button>':''}</div></div>
   <div class="row"><small>${esc(s.notice)}</small><small id="remaining">剩 ${deck.length-s.flips.length} / ${deck.length} 张</small></div>
   <div class="cards classic ${deck.length===10?'short':''} ${choosing?'choosing':''}">${deck.map(([pic,name],i)=>s.flips.includes(i)?
    `<button class="back" data-card="${i}" aria-label="恢复第${i+1}张" ${choosing?'disabled':''}>✦</button>`:
    `<button data-card="${i}"><span>${pic}</span>${name}</button>`).join('')}</div>`
 }else if(s.host)html+='<button class="primary" data-act="again">再来一局</button>'
 $('play').innerHTML=wait?html:html+'<div class="row foot"><button data-act="leave">离开房间</button>' + '</div>'
}
let flipTimer
function toggleLocalCard(button,i){
 const s=current
 const flipped=new Set(s.flips)
 const restore=flipped.delete(i)
 if(!restore)flipped.add(i)
 s.flips=[...flipped].sort((a,b)=>a-b)
 s.flipRev=(s.flipRev||0)+1
 button.classList.toggle('back',!restore)
 if(restore){
  const [name,img]=s.board[i]
  button.removeAttribute('aria-label')
  button.innerHTML=`<span>${whoPic(img)}</span>${esc(name)}`
 }else{
  button.setAttribute('aria-label','恢复第'+(i+1)+'张')
  button.textContent='✦'
 }
 $('remaining').textContent=`剩 ${s.board.length-flipped.size} / ${s.board.length} 张`
 $('play').dataset.last=JSON.stringify({...s,left:0,board:null,choosing})
 clearTimeout(flipTimer)
 flipTimer=setTimeout(poll,120)
}
$('play').onclick=e=>{
 const b=e.target.closest('button')
 if(!b||pending)return
 const {card,act:a}=b.dataset
 if(a==='settings')return openPacks()
 if(card!=null&&!choosing)return toggleLocalCard(b,+card)
 if(card!=null)return act('guess',{value:+card,deal:current.deal})
 if(a==='choose'){
  if(current.flips.length===current.board.length)return message(new Error('请先翻回至少一张牌'))
  return act('choose')
 }
 if(a==='pass'&&current.finalTurn&&!confirm('跳过将直接结束本局，确定放弃最后一次猜题机会吗？'))return
 if(a==='leave'&&current.phase==='play'&&!confirm('暂离后计时继续，可从大厅返回。'))return
 if(a)act(a)
}

$('finish').onclick=()=>{
 if(confirm('结束本局并揭晓所有身份？')){
  $('help').close()
  act('end')
 }
}

let packCode
function openPacks(){
 if(!current.host||current.phase!=='wait')return
 packCode=current.code
 const {decks,sizes}=current
 const draft=new Set(current.selected||[decks[current.deck]])
 const list=$('packList')
 function refreshSelection(){
  for(const button of list.children){
   const checked=draft.has(decks[button.dataset.index])
   button.classList.toggle('gold',checked)
   button.setAttribute('aria-pressed',checked)
  }
  $('allPacks').textContent=draft.size===decks.length?'取消全选':'全选'
  $('savePacks').disabled=!draft.size
  $('packCount').textContent='已选 '+draft.size+' / '+decks.length+' 类 · '+[...draft].reduce((n,k)=>n+sizes[k],0)+' 张'
 }
 list.innerHTML=decks.map((n,i)=>`<button data-index="${i}">${esc(n)}<small>${sizes[n]} 张</small></button>`).join('')
 list.scrollTop=0
 list.onclick=e=>{
  const button=e.target.closest('button')
  if(!button)return
  const name=decks[button.dataset.index]
  if(draft.has(name))draft.delete(name)
  else draft.add(name)
  refreshSelection()
 }
 $('allPacks').onclick=()=>{
  if(draft.size===decks.length)draft.clear()
  else decks.forEach(n=>draft.add(n))
  refreshSelection()
 }
 $('savePacks').onclick=()=>{
  if(pending||!draft.size)return
  $('packDialog').close()
  act('deck',{value:decks.filter(n=>draft.has(n))})
 }
 refreshSelection()
 $('packDialog').showModal()
}
