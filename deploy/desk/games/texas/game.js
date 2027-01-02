const $=id=>document.getElementById(id)
const esc=v=>String(v).replaceAll('&','&amp;').replaceAll('<','&lt;').replaceAll('>','&gt;')
const roomGame='texas'
const roomPayload=data=>data
function exitGameView(){}
const range=n=>Array.from({length:n},(_,i)=>i)
function action(key,label,off=false,style='gold'){
 return `<button data-act="${key}" class="${style}" ${off?'disabled':''}>${label}</button>`
}
function waitingRoom(s,me){
 const ready=s.players.length>=2&&s.players.every(p=>p===me||p.ready&&p.online)
 return `<div class="settings"><div class="row"><b>对局手数</b><output id="handCount" for="rounds">${s.rounds} 手</output></div>
 ${s.host?`<div class="chipSlider"><button type="button" data-step="-5">−5</button>
 <input id="rounds" type="range" min="5" max="100" step="5" value="${s.rounds}" aria-label="对局手数">
 <button type="button" data-step="5">+5</button></div>`:''}</div>
 <div class="row"><b>玩家 · ${s.players.length}/8</b><button onclick="showFriends()">邀请好友</button></div>
 ${seats(s)}${s.host?action('start',ready?'开始游戏':'等待玩家准备',!ready,'primary'):action('ready',me.ready?'取消准备':'准备',false,'primary')}`
}
function cardFace(c){
 if(c==null)return '<i class="poker blank"></i>'
 const suit=Math.floor(c/13)
 return `<i class="poker ${suit===1||suit===2?'red':''}">${'23456789TJQKA'[c%13].replace('T','10')}<em>${'♠♥♦♣'[suit]}</em></i>`
}
function seats(s){
 const waiting=s.phase==='wait',live=s.phase==='play'
 return '<div class="roster">'+s.players.map(p=>{
  const status=waiting?(p.id===s.owner?'👑 房主':p.ready?'已准备':'未准备'):
    p.rank||(!p.fold&&!p.stack&&live?'全下':p.note)
  return `<div class="player ${p.id===s.me?'self':''} ${s.turn===p.id?'active':''} ${p.fold?'out':''}">
  <b>${p.dealer?'Ⓓ':faces[p.seat]} ${esc(p.nick)}${p.id===s.me?' · 我':''}</b>
  <strong>${p.stack.toLocaleString()} 筹码</strong>
  <small>${p.online?'':'离线 · '}${status}${live&&p.bet?' '+p.bet:''}</small>
  ${!live&&!waiting&&p.cards.length?'<div class="cards mini">'+p.cards.map(cardFace).join('')+'</div>':''}
  ${p.won?'<b class="award">赢得 '+p.won+'</b>':''}</div>`
 }).join('')+'</div>'
}
function controls(s,me){
 const turn=s.players.find(p=>p.id===s.turn)
 const mine=turn===me
 return `<div class="moves"><div class="row"><b>${mine?'轮到你了':esc(turn.nick)+' 行动中'}</b><b id="clock">${s.seconds}s</b></div>
 ${mine?`<div class="buttons">${action('fold','Fold',false,'')}${s.call?action('call',(s.call===me.stack?'全下跟注 ':'跟注 ')+s.call):action('check','Pass')}
 ${s.canRaise?action('all','All In!',false,'coral'):''}</div>
 ${s.canRaise&&s.minimum<s.maximum?`<form id="raiseForm">
 <div class="row"><label for="amount">加注至 <output id="chipTotal" for="amount">${s.minimum}</output></label><button class="mint">确认加注</button></div>
 <div class="chipSlider">
 <button type="button" data-step="-5">−5</button>
 <input id="amount" type="range" step="5" min="${s.minimum}" max="${s.maximum-s.maximum%5}" value="${s.minimum}">
 <button type="button" data-step="5">+5</button>
 </div></form>`:''}`:''}</div>`
}
function tableView(s,me){
 const live=s.phase==='play',done=s.phase==='done'
 const street={0:'翻牌前',3:'翻牌',4:'转牌',5:'河牌'}[s.board.length]
 const ranking=[...s.players].sort((a,b)=>b.stack-a.stack)
 return `<div class="row"><b>第 ${s.round} / ${s.rounds} 手 · ${live?street:'结算'}</b><small>盲注 5 / 10</small></div>
 <div class="felt"><div class="pot">底池　<b>${s.pot.toLocaleString()}</b></div>
 <div class="cards">${range(5).map(i=>cardFace(s.board[i])).join('')}</div>
 ${live&&me.cards.length?`<div class="pocket"><div class="cards">${me.cards.map(cardFace).join('')}</div><div><b>${me.fold?'已弃牌':'我的底牌'}</b><br>剩余 ${me.stack} · 已下 ${me.bet}</div></div>`:''}</div>
 ${live?controls(s,me):s.pots.map((p,i)=>`<div class="potResult"><b>${i?'边池 '+i:'主池'} · ${p.size}</b>　${p.winners.map(esc).join('、')} ${p.winners.length>1?'平分':'获胜'}</div>`).join('')}
 ${seats(s)}
 ${done?'<h2>🏆 最终排名</h2>'+ranking.map(p=>`<div class="row rank"><b>${ranking.findIndex(x=>x.stack===p.stack)+1}　${esc(p.nick)}</b><strong>${p.stack}</strong></div>`).join(''):''}
 ${live?'':s.host?action(done?'again':'next',done?'再来一局':'下一手',false,'primary'):'<p>等待房主继续</p>'}`
}
function display(s){
 const old=current
 current=s
 if(old?.code===s.code&&old.stamp===s.stamp&&JSON.stringify({...s,seconds:0})===JSON.stringify({...old,seconds:0})){
  if($('clock'))$('clock').textContent=s.seconds+'s'
  return
 }
 const me=s.players.find(p=>p.id===s.me)
 const prior=old?.stamp===s.stamp?$('amount')?.value:null
 $('playerPanel').hidden=$('playerLobby').hidden=true
 $('play').hidden=false
 $('play').innerHTML=`<div class="row title"><b>${esc(s.title)}</b><small>房号 ${s.code}</small></div>
 ${s.phase==='wait'?waitingRoom(s,me):tableView(s,me)}
 <div class="foot">${action('leave','离开房间',false,'')}</div>`
 if(prior!=null&&$('amount'))$('amount').value=prior
 syncSlider()
}
function syncSlider(){
 const slider=$('rounds')||$('amount')
 if(!slider)return
 if(slider.id==='rounds')$('handCount').textContent=slider.value+' 手'
 else $('chipTotal').textContent=slider.value
 for(const b of slider.parentElement.querySelectorAll('[data-step]')){
  const next=slider.valueAsNumber+Number(b.dataset.step)
  b.disabled=next<Number(slider.min)||next>Number(slider.max)
 }
}
$('play').oninput=e=>{if(e.target.type==='range')syncSlider()}
$('play').onchange=e=>{if(e.target.id==='rounds'&&+e.target.value!==current.rounds)act('rounds',{value:+e.target.value})}
$('play').onsubmit=e=>{
 e.preventDefault()
 const amount=+$('amount').value
 if(amount!==current.maximum||confirm('确认全下？'))act('raise',{amount})
}
$('play').onclick=e=>{
 const step=e.target.closest('[data-step]')?.dataset.step
 if(step){
  if(pending)return
  const slider=$('rounds')||$('amount')
  slider.valueAsNumber+=Number(step)
  if(slider.id==='rounds')act('rounds',{value:slider.valueAsNumber})
  return syncSlider()
 }
 const a=e.target.closest('[data-act]')?.dataset.act
 if(!a||pending)return
 if(a==='all'){if(confirm('确认投入剩余全部筹码？'))act('raise',{amount:current.maximum});return}
 if(a==='leave'&&['play','reveal'].includes(current.phase)&&!confirm('暂离后仍保留座位，轮到你时可能自动弃牌。确定离开？'))return
 act(a)
}
