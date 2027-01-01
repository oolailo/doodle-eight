const $=id=>document.getElementById(id)
const esc=v=>String(v).replaceAll('&','&amp;').replaceAll('<','&lt;').replaceAll('>','&gt;')
const roomGame='dice'
const roomPayload=data=>data
let selected=new Set(),rolling=false,animationTimer
function exitGameView(){stopShake();resetTray()}
function resetTray(){clearTimeout(animationTimer);rolling=false;selected.clear()}
const range=n=>Array.from({length:n},(_,i)=>i)
const pips=['','5','19','159','1379','13579','134679']
function dots(n){
 return [...pips[n]].map(k=>`<i style="grid-area:${Math.ceil(k/3)}/${(k-1)%3+1}"></i>`).join('')
}
const symbol=n=>`<i role="img" aria-label="${n} 点" class="mini f${n}">${dots(n)}</i>`
document.querySelectorAll('[data-run]').forEach(el=>{
 el.innerHTML=range(+el.dataset.length||5).map(i=>symbol(+el.dataset.run+i)).join('')
})
$('values').innerHTML=range(6).map(i=>{
 const three=i===0?1000:100*(i+1)
 return '<tr><th>'+symbol(i+1)+'</th><td>'+([100,0,0,0,50,0][i]||'—')+'</td><td>'+three+'</td><td>'+three*2+'</td><td>'+three*4+'</td><td>'+three*8+'</td></tr>'
}).join('')
const sides=['','rotateY(0deg)','rotateY(90deg)','rotateX(90deg)','rotateX(-90deg)','rotateY(-90deg)','rotateY(180deg)']
const cube=range(6).map(i=>`<i class="face f${i+1}" style="transform:${sides[i+1]} translateZ(var(--half))">${dots(i+1)}</i>`).join('')
function die(n,i,enabled,locked){
 const rotation=sides[n||1].replace(/\((-?\d+)/,(_,v)=>'('+(-Number(v)))
 return `<button class="die ${locked?'kept':''} ${n?'':'empty'}" data-die="${i}" aria-label="第${i+1}颗，${n?n+' 点':'待投'}" aria-pressed="${selected.has(i)}" ${enabled?'':'disabled'}>
 <span class="toss"><span class="cube" style="--end:${rotation}">${cube}</span></span></button>`
}
function roster(s,waiting){
 return '<div class="roster">'+s.players.map(p=>`<div class="player ${p.id===s.me?'self':''}"><b>${faces[p.seat]} ${esc(p.nick)}${p.id===s.me?'（我）':''}</b>
 ${waiting?'':`<strong class="livePoints">本轮 ${p.live==null?'—':p.live+' 分'}</strong><small>累计 ${p.score} 分</small>`}
 <small>${!p.online?'离线':waiting?(s.owner===p.id?'👑 房主':p.ready?'✓ 已准备':'未准备'):p.bust?'💥 爆骰':p.confirmed?'🔒 已收分':'暂存中'}</small></div>`).join('')+'</div>'
}
function action(key,label,off=false,style='gold'){
 return `<button data-act="${key}" class="${style}" ${off?'disabled':''}>${label}</button>`
}
function waitingRoom(s,me){
 const ready=s.players.length>=2&&s.players.every(p=>p===me||p.ready&&p.online)
 return `<div class="row settings"><b>对局轮数</b>${s.host?'<select id="rounds" aria-label="对局轮数">'+range(10).map(i=>`<option value="${i+1}" ${i+1===s.rounds?'selected':''}>${i+1} 轮</option>`).join('')+'</select>':'<b>'+s.rounds+' 轮</b>'}</div>
 <div class="row"><b>玩家 · ${s.players.length}/8</b><button onclick="showFriends()">邀请好友</button></div>
 ${roster(s,true)}${s.host?action('start',ready?'开始游戏':'等待玩家准备',!ready,'primary'):action('ready',me.ready?'取消准备':'准备',false,'primary')}`
}
function confirmedCount(s){
 return s.players.filter(p=>p.confirmed).length+' / '+s.players.length+' 已完成'
}
function planMask(){
 return [...selected].reduce((m,i)=>m|(1<<i),0)
}
function scoringControls(s){
 const plans=s.options[planMask()]
 const left=range(6).filter(i=>!(s.locked>>i&1)&&!selected.has(i)).length
 const choice=plans?`<select id="plan" aria-label="选择计分方式">${plans.map(([points,label],i)=>`<option value="${i}">${label}　+${points} 分</option>`).join('')}</select>`:
  '<span>'+(selected.size?'所选骰子无法全部计分，请重新选择':'点选要计分的骰子，或选择推荐组合')+'</span>'
 return `<div class="pick">${choice}</div><div class="controls">
 ${action('best','推荐',false,'')}${action('roll',left?'暂存并重投 '+left+' 颗':'满骰重投 6 颗',!plans,'mint')}
 ${action('confirm','收分'+(plans?' '+(s.points+plans[0][0]):''),!plans)}</div>`
}
function playArea(s,me){
 const can=!me.confirmed&&s.rolls>0
 const hint=me.bust?'💥 爆骰！本轮清零':me.confirmed?'已收分，等待其他玩家':!s.rolls?'摇出你的六颗骰子':'选骰计分 · 满骰可重投六颗'
 const controls=me.confirmed?'<p>等待全员完成后开骰</p>':can?scoringControls(s):'<div class="controls">'+action('roll','🎲 摇骰子')+'</div>'
 return `<div class="row"><b>第 ${s.round} / ${s.rounds} 轮</b><small class="confirmedCount">${confirmedCount(s)}</small></div>
 <div class="felt"><div class="score" aria-live="polite">${s.rolls?(me.confirmed?'本轮得分':'暂存分')+'<strong>'+s.points+' 分</strong>':'✦ 我的骰盅 ✦'}</div>
 <div class="tray">${range(6).map(i=>die(s.hand[i],i,can&&!(s.locked>>i&1),s.locked>>i&1)).join('')}</div>
 <div class="hint">${hint}</div></div>
 ${s.label&&!me.bust?'<small>已计分 · '+esc(s.label)+'</small>':''}
 <div id="choices">${controls}</div>
 ${!me.confirmed&&navigator.maxTouchPoints?'<div class="shakeBar"><button id="shake" data-act="shake" aria-pressed="false">开启摇一摇</button><small id="shakeNote" role="status"></small></div>':''}
 ${s.hot.length?`<div class="revealRows"><b class="hotSummary">本轮满骰记录${me.bust?' · 已清零':''}</b>${hotRows(s)}</div>`:''}
 ${roster(s,false)}`
}
function scoreTable(s,totals){
 const rounds=range(s.round).reverse()
 const cells=totals.map(p=>{
  const rank=totals.findIndex(x=>x.score===p.score)+1
  const medal=['🥇','🥈','🥉'][rank-1]
  return `<tr class="${p.id===s.me?'mine':''}">
   <th scope="row"><span aria-label="第${rank}名">${medal||rank}</span> ${esc(p.nick)}${p.id===s.me?'（我）':''}</th>
   <td>${p.score}</td>${rounds.map(r=>`<td>${p.history[r]}</td>`).join('')}
  </tr>`
 }).join('')
 return `<h2>${s.phase==='done'?'🏆 总分排名':'累计排名'} · ${s.round}/${s.rounds} 轮</h2>
 <div class="ledger" tabindex="0" role="region" aria-label="逐轮得分与总分">
  <table><thead><tr><th scope="col">名次 · 玩家</th><th scope="col">总分</th>
  ${rounds.map(r=>`<th scope="col">第 ${r+1} 轮</th>`).join('')}</tr></thead>
  <tbody>${cells}</tbody></table>
 </div><small class="ledgerNote">同分并列${s.round>1?' · 左右滑动查看各轮得分':''}</small>`
}
function hotRows(p){
 return p.hot.map((h,i)=>`<div class="result hotRow"><b>满骰 ${i+1}</b><span class="miniHand">${h.hand.map(symbol).join('')}</span><b>+${h.points}</b><small>${esc(h.label)}</small></div>`).join('')
}
function revealPlayer(p){
 const details=p.hot.length
 return (details?`<div class="hotSummary"><b>${esc(p.nick)}</b><b>本轮 +${p.points}</b></div>${hotRows(p)}`:'')+
  `<div class="result"><b>${details?'最后一组':esc(p.nick)}</b><span class="miniHand">${p.hand.map(symbol).join('')}</span><b>+${p.subtotal}</b><small>${esc(p.label)}</small></div>`
}
function results(s){
 const done=s.phase==='done', rows=s.results
 const totals=[...rows].sort((a,b)=>b.score-a.score)
 const best=done?totals:rows,field=done?'score':'points'
 const leaders=best.filter(p=>p[field]===best[0][field]).map(p=>esc(p.nick)).join('、')
 const reveal=`<h2>第 ${s.round} 轮开骰</h2><div class="revealRows">${rows.map(revealPlayer).join('')}</div>`
 const table=scoreTable(s,totals)
 return `<div class="victory"><b>${done?'👑 骰子王':'第 '+s.round+' 轮 · 领先'}</b><h2>${leaders}</h2>${done?'总分 ':''}${best[0][field]} 分</div>
 ${done?table+reveal:reveal+table}
 ${s.host?action(done?'again':'next',done?'再来一局':'开始下一轮',false,'primary'):'<p>等待房主继续</p>'}`
}
function display(s){
 const old=current
 if(old&&JSON.stringify(old)===JSON.stringify(s))return
 const same=s.phase==='play'&&s.stamp===old?.stamp
 // A score update from another seat must not interrupt a roll or selection.
 if(same&&s.players.find(p=>p.id===s.me).confirmed===old.players.find(p=>p.id===s.me).confirmed&&JSON.stringify({...old,players:null})===JSON.stringify({...s,players:null})){
  current=s
  $('play').querySelector('.roster').outerHTML=roster(s,false)
  $('play').querySelector('.confirmedCount').textContent=confirmedCount(s)
  return
 }
 const thrown=same&&s.rolls>old.rolls
 const moving=new Set(range(6).filter(i=>!(s.locked>>i&1)))
 if(!same||thrown)resetTray()
 current=s
 $('playerPanel').hidden=$('playerLobby').hidden=true
 const root=$('play'), me=s.players.find(p=>p.id===s.me)
 root.hidden=false
 root.innerHTML=`<div class="row title"><b>${esc(s.title)}</b><small>房号 ${s.code}</small></div>`+
 (s.phase==='wait'?waitingRoom(s,me):s.phase==='play'?playArea(s,me):results(s))+
 '<div class="row foot">'+action('leave','离开房间',false,'')+(s.canAbort?action('abort','解散本局',false,''):'')+'</div>'
 syncShake()
 if(thrown){
  rolling=true
  root.querySelectorAll('[data-die]').forEach((b,i)=>{
   if(moving.has(i)){b.style.setProperty('--delay',i*32+'ms');b.classList.add('rolling')}
  })
  root.querySelector('.score').classList.add('conceal')
  animationTimer=setTimeout(()=>{
   rolling=false
   root.querySelector('.score')?.classList.remove('conceal')
   root.querySelectorAll('.rolling').forEach(b=>b.classList.remove('rolling'))
  },matchMedia('(prefers-reduced-motion: reduce)').matches?0:850)
 }
}
function updateSelection(){
 resetMotion()
 for(const b of document.querySelectorAll('[data-die]'))b.setAttribute('aria-pressed',selected.has(+b.dataset.die))
 $('choices').innerHTML=scoringControls(current)
}
function submitDice(a){
 act(a,{rolls:current.rolls,indices:[...selected],choice:Number($('plan')?.value||0)})
}
$('play').onchange=e=>{
 if(e.target.id==='rounds')act('rounds',{value:+e.target.value})
 if(e.target.id==='plan'){
  const [points]=current.options[planMask()][+e.target.value]
  document.querySelector('[data-act=confirm]').textContent='收分 '+(current.points+points)
 }
}
$('play').onclick=e=>{
 const b=e.target.closest('button')
 if(!b||b.disabled||pending||rolling)return
 const {die,act:a}=b.dataset
 if(a==='shake')return toggleShake()
 if(die!=null){
  if(!selected.delete(+die))selected.add(+die)
  return updateSelection()
 }
 if(a==='best'){
  const [mask]=Object.entries(current.options).sort((a,b)=>b[1][0][0]-a[1][0][0])[0]
  selected=new Set(range(6).filter(i=>mask>>i&1))
  return updateSelection()
 }
 if(a==='abort'&&!confirm('有玩家离线超过 30 秒。结束整局并清空分数，返回准备区？'))return
 if(a==='leave'&&['play','reveal'].includes(current.phase)&&!confirm('离开后其他玩家需要等待你回来，确定暂离？'))return
 if(a)submitDice(a)
}

// Detect two opposing changes of acceleration. Motion samples stay on the device.
let shakeOn=false,askingMotion=false,motionNote='',previousMotion,firstImpulse,blockedUntil=0
function resetMotion(){
 previousMotion=null
 firstImpulse=null
}
function stopShake(){
 shakeOn=false
 motionNote=''
 syncShake()
}
function syncShake(){
 window.removeEventListener('devicemotion',onMotion)
 resetMotion()
 const button=$('shake')
 if(!button)return
 button.setAttribute('aria-pressed',String(shakeOn))
 button.textContent=shakeOn?'✓ 摇一摇已开':'开启摇一摇'
 $('shakeNote').textContent=motionNote||(!current.rolls?'摇动手机投出六颗骰子':shakeOn?'选中后摇手机，点开关可关闭':'选好组合后摇动重投')
 if(shakeOn&&!document.hidden)window.addEventListener('devicemotion',onMotion)
}
async function toggleShake(){
 if(askingMotion)return
 if(shakeOn)return stopShake()
 const Motion=window.DeviceMotionEvent
 if(!window.isSecureContext||!Motion){
  motionNote=window.isSecureContext?'浏览器不支持，请点按钮投骰':'请通过 HTTPS 开启摇一摇'
  return syncShake()
 }
 askingMotion=true
 const code=current.code
 try{
  const allowed=!Motion.requestPermission||await Motion.requestPermission()==='granted'
  if(current?.code!==code||!$('shake'))return
  shakeOn=allowed
  motionNote=allowed?'':'未授权，请点按钮投骰'
 }catch{motionNote='无法获取运动权限，请点按钮投骰'}
 finally{askingMotion=false;syncShake()}
}
function onMotion(e){
 const now=performance.now()
 if(!shakeOn||document.hidden||pending||rolling||now<blockedUntil||
    document.querySelector('dialog[open]')||current?.phase!=='play'||
    current.players.find(p=>p.id===current.me)?.confirmed)return resetMotion()
 if(current.rolls>0&&(!selected.size||!$('plan')))return resetMotion()
 const a=e.accelerationIncludingGravity||e.acceleration
 if(!a)return
 const sample=[a.x,a.y,a.z]
 if(!sample.every(Number.isFinite))return
 const prev=previousMotion
 previousMotion={sample,now}
 if(!prev||now-prev.now>250){firstImpulse=null;return}
 const delta=sample.map((v,i)=>v-prev.sample[i])
 const strength=Math.hypot(...delta)
 if(strength<12)return
 if(!firstImpulse||now-firstImpulse.now>500){
  firstImpulse={delta,now,strength}
  return
 }
 if(now-firstImpulse.now<55)return
 const dot=delta.reduce((sum,v,i)=>sum+v*firstImpulse.delta[i],0)
 if(dot>-.4*strength*firstImpulse.strength)return
 blockedUntil=now+1500
 resetMotion()
 submitDice('roll')
}
document.addEventListener('visibilitychange',syncShake)
