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
function display(s){
 if(current?.stamp!==s.stamp)choosing=false
 if(session&&session.key!==s.me)stopVoice()
 if(s.deal&&!s.board&&current?.deal===s.deal)s.board=current.board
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
  return `<div class="person ${p===active?'active':''}"><strong>${face}</strong><span>${p===me?'我':esc(p.nick)}${p.voice?' 🎧':''}</span><small>${!p.online?'离线':wait?(p.ready?'已准备':'在座'):p.solved?'已猜中 · ':p.guessed?'已猜错 · ':''} ${p.score}分</small></div>`
 }).join('')
 let html=`<div class="row"><b>${esc(s.title)} · ${s.code}</b><small>${s.players.length}/8 人 · ${esc(s.decks[s.deck]||"暂无可用题库")}</small></div>`
 if(wait){
  const counts=s.decks.map((n,i)=>s.sizes[n])
  html+=`<h2>选择题库 <small>${counts.length} 类 · ${counts.reduce((a,b)=>a+b,0)} 张</small></h2><div class="packs">${s.decks.map((n,i)=>`<button data-pack="${i}" class="${i===s.deck?'gold':''}" ${s.host?'':'disabled'}>${esc(n)}<small>${counts[i]} 张</small></button>`).join('')}</div><p>本局 ${Math.min(32,counts[s.deck]||0)} 张 · 每人 60 秒 · 开麦后轮流提问</p>`
 }
 if(!wait&&!play)html+='<h2>身份揭晓</h2>'
 html+='<div class="people">'+people+'</div>'
 if(wait){
  const can=s.decks.length>0&&s.players.length>=2&&s.players.every(p=>p===me||p.ready&&p.online)
  html+=`<div class="row"><button onclick="showFriends()">邀请好友</button><button class="gold" data-act="${s.host?'start':'ready'}" ${s.host&&!can?'disabled':''}>${s.host?(can?'开始游戏':'等待玩家准备'):me.ready?'取消准备':'准备'}</button></div>`
 }else if(play){
  html+=`<div class="turn"><div class="row"><b>第 ${s.round} 轮 · ${mine?'轮到我':esc(active.nick)}提问</b><b id="seconds">${s.left}s</b></div>
   <div class="row"><small>${choosing?'仅一次 · 点牌即提交':mine?'可多轮提问 · 仅猜一次':me.guessed?'本局已猜过 · 请帮忙回答':'请用语音回答是或否'}</small>${mine?'<button data-act="pass">跳过</button><button class="gold" data-act="choose">'+(choosing?'取消猜题':'猜题')+'</button>':''}</div></div>
   <div class="row"><small>${esc(s.notice)}</small><small>剩 ${deck.length-s.flips.length} / ${deck.length} 张</small></div>
   <div class="cards classic ${deck.length===10?'short':''} ${choosing?'choosing':''}">${deck.map(([pic,name],i)=>s.flips.includes(i)?
    `<button class="back" data-card="${i}" aria-label="恢复第${i+1}张" ${choosing?'disabled':''}>✦</button>`:
    `<button data-card="${i}"><span>${pic}</span>${name}</button>`).join('')}</div>`
 }else if(s.host)html+='<button class="primary" data-act="again">再来一局</button>'
 $('play').innerHTML=html+'<div class="row foot"><button data-act="leave">离开房间</button>' + '</div>'
}
$('play').onclick=e=>{
 const b=e.target.closest('button')
 if(!b||pending)return
 const {pack,card,act:a}=b.dataset
 if(pack!=null)return act('deck',{value:current.decks[+pack]})
 if(card!=null)return act(choosing?'guess':'flip',{value:+card,deal:current.deal})
 if(a==='choose'){choosing=!choosing;return display(current)}
 if(a==='leave'&&current.phase==='play'&&!confirm('暂离后计时继续，可从大厅返回。'))return
 if(a)act(a)
}

$('finish').onclick=()=>{
 if(confirm('结束本局并揭晓所有身份？')){
  $('help').close()
  act('end')
 }
}
