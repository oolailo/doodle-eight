const $=id=>document.getElementById(id)
const esc=v=>String(v).replaceAll('&','&amp;').replaceAll('<','&lt;').replaceAll('>','&gt;')
const roomGame='dice'
const roomPayload=data=>data
let selected=new Set(),rolling=false,animationTimer
function exitGameView(){clearTimeout(animationTimer);rolling=false;selected.clear()}
const range=n=>Array.from({length:n},(_,i)=>i)
const pips=['','5','19','159','1379','13579','134679']
function dots(n){
 return [...pips[n]].map(k=>`<i style="grid-area:${Math.ceil(k/3)}/${(k-1)%3+1}"></i>`).join('')
}
const symbol=n=>`<i role="img" aria-label="${n} 点" class="mini f${n}">${dots(n)}</i>`
document.querySelectorAll('[data-run]').forEach(el=>{
 el.innerHTML=range(5).map(i=>symbol(+el.dataset.run+i)).join('')
})
$('values').innerHTML=range(6).map(i=>{
 const three=i===0?1000:100*(i+1)
 return '<tr><th>'+symbol(i+1)+'</th><td>'+([100,0,0,0,50,0][i]||'—')+'</td><td>'+three+'</td><td>'+three*2+'</td><td>'+three*4+'</td></tr>'
}).join('')
const sides=['','rotateY(0deg)','rotateY(90deg)','rotateX(90deg)','rotateX(-90deg)','rotateY(-90deg)','rotateY(180deg)']
const cube=range(6).map(i=>`<i class="face f${i+1}" style="transform:${sides[i+1]} translateZ(var(--half))">${dots(i+1)}</i>`).join('')
function die(n,i,enabled){
 const rotation=sides[n||1].replace(/\((-?\d+)/,(_,v)=>'('+(-Number(v)))
 return `<button class="die ${n?'':'empty'}" data-die="${i}" aria-label="第${i+1}颗，${n?n+' 点':'待投'}" aria-pressed="${selected.has(i)}" ${enabled?'':'disabled'}>
 <span class="toss"><span class="cube" style="--end:${rotation}">${cube}</span></span></button>`
}
function roster(s,waiting){
 return '<div class="roster">'+s.players.map(p=>`<div class="player ${p.id===s.me?'self':''}"><b>${faces[p.seat]} ${esc(p.nick)}${p.id===s.me?'（我）':''}</b>
 <small>${!p.online?'离线':waiting?(s.owner===p.id?'👑 房主':p.ready?'✓ 已准备':'未准备'):p.confirmed?'🔒 已确认':'摇骰中'}</small></div>`).join('')+'</div>'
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
function playArea(s,me){
 const can=!me.confirmed&&s.rolls>0&&s.rolls<3
 const count=s.players.filter(p=>p.confirmed).length
 const hint=me.confirmed?'已锁定，等待其他玩家':!s.rolls?'摇出你的五颗骰子':s.rolls===3?'重投已用完，请确认':'点选要重投的骰子 · 还可重投 '+(3-s.rolls)+' 次'
 return `<div class="row"><b>第 ${s.round} / ${s.rounds} 轮</b><small>${count} / ${s.players.length} 已确认</small></div>
 <div class="felt"><div class="score" aria-live="polite">${s.rolls?esc(s.label)+'<strong>'+s.points+' 分</strong>':'✦ 我的骰盅 ✦'}</div>
 <div class="tray">${range(5).map(i=>die(s.hand[i],i,can)).join('')}</div>
 <div class="hint">${hint}</div></div>
 <div class="controls">${me.confirmed?'<b>🔒 已确认 · 全员确认后开骰</b>':!s.rolls?action('roll','🎲 摇骰子'): (can?action('all',selected.size===5?'取消全选':'全选',false,'')+action('roll','重投 '+selected.size+' 颗',!selected.size,'mint'):'')+action('confirm','确认完成')}</div>
 ${roster(s,false)}`
}
function results(s){
 const done=s.phase==='done', rows=[...s.results]
 const totals=[...rows].sort((a,b)=>b.score-a.score)
 const best=done?totals:rows,field=done?'score':'points'
 const leaders=best.filter(p=>p[field]===best[0][field]).map(p=>esc(p.nick)).join('、')
 return `<div class="victory"><b>${done?'👑 骰子王':'第 '+s.round+' 轮 · 领先'}</b><h2>${leaders}</h2>${best[0][field]} 分</div>
 <h2>第 ${s.round} 轮开骰</h2>${rows.map(p=>`<div class="result"><b>${esc(p.nick)}</b><span class="miniHand">${p.hand.map(symbol).join('')}</span><b>+${p.points}</b><small>${esc(p.label)}</small></div>`).join('')}
 <h2>累计排名</h2>${totals.map(p=>`<div class="row rank"><b>${totals.findIndex(x=>x.score===p.score)+1} · ${esc(p.nick)}${p.id===s.me?'（我）':''}</b><b>${p.score} 分</b></div>`).join('')}
 ${s.host?action(done?'again':'next',done?'再来一局':'开始下一轮',false,'primary'):'<p>等待房主继续</p>'}`
}
function display(s){
 const old=current
 if(old&&JSON.stringify(old)===JSON.stringify(s))return
 const same=s.phase==='play'&&s.stamp===old?.stamp
 const thrown=same&&s.rolls>old.rolls
 const moving=thrown?(old.rolls?new Set(selected):new Set(range(5))):new Set()
 if(!same||thrown)exitGameView()
 current=s
 $('playerPanel').hidden=$('playerLobby').hidden=true
 const root=$('play'), me=s.players.find(p=>p.id===s.me)
 root.hidden=false
 root.innerHTML=`<div class="row title"><b>${esc(s.title)}</b><small>房号 ${s.code}</small></div>`+
 (s.phase==='wait'?waitingRoom(s,me):s.phase==='play'?playArea(s,me):results(s))+
 '<div class="row foot">'+action('leave','离开房间',false,'')+(s.canAbort?action('abort','解散本局',false,''):'')+'</div>'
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
 for(const b of document.querySelectorAll('[data-die]'))b.setAttribute('aria-pressed',selected.has(+b.dataset.die))
 const roll=document.querySelector('[data-act=roll]')
 roll.disabled=!selected.size
 roll.textContent='重投 '+selected.size+' 颗'
 document.querySelector('[data-act=all]').textContent=selected.size===5?'取消全选':'全选'
}
$('play').onchange=e=>{if(e.target.id==='rounds')act('rounds',{value:+e.target.value})}
$('play').onclick=e=>{
 const b=e.target.closest('button')
 if(!b||b.disabled||pending||rolling)return
 const {die,act:a}=b.dataset
 if(die!=null){
  if(!selected.delete(+die))selected.add(+die)
  return updateSelection()
 }
 if(a==='all'){selected=selected.size===5?new Set():new Set(range(5));return updateSelection()}
 if(a==='abort'&&!confirm('有玩家离线超过 30 秒。结束整局并清空分数，返回准备区？'))return
 if(a==='leave'&&['play','reveal'].includes(current.phase)&&!confirm('离开后其他玩家需要等待你回来，确定暂离？'))return
 if(a)act(a,{rolls:current.rolls,indices:[...selected]})
}
