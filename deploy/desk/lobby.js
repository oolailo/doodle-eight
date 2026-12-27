function lobbyMarkup(){
 return `<style>
 #playerLobby{text-align:left;margin-top:16px}
 #playerLobby .row{flex-wrap:wrap}
 #playerLobby button{font-size:14px;padding:8px 12px}
 #playerLobby .gold{background:#ffcf36}
 #playerLobby .row input{width:90px;min-width:84px}
 .roomList{display:grid;grid-template-columns:repeat(auto-fit,minmax(min(100%,290px),1fr));gap:12px}
 .roomCard{padding:14px;background:#fff;border:2px solid;border-radius:16px;box-shadow:2px 3px #242333}
 .roomCard p{margin:9px 0}
 .roomCard small{border-radius:20px;background:#d4f7e4;padding:4px 9px;font-weight:700}
 .roomCard.live small{background:#ffe3ce}
 #playerLobby button:disabled,.primary:disabled{opacity:.58;box-shadow:none;cursor:default}
 #app:has(#playerLobby:not([hidden]))>svg{max-width:280px}
 </style>
 <div class="row"><h2>游戏大厅</h2><button id="refreshLobby">刷新房间</button></div>
 <div class="bank"><div class="row"><select id="newRoomType" aria-label="房间类型"><option value="public">公共房</option><option value="private">私人房</option></select><button class="gold" onclick="send('create',{public:$('newRoomType').value==='public'})">＋ 创建房间</button></div>
 <p>公共房会显示在大厅。私人房仅凭房号或邀请链接进入。</p>
 <div class="row"><input id=room aria-label="六位房号" inputmode=numeric maxlength=6 placeholder="六位房号"><button onclick="send('join',{code:room.value.trim()})">加入</button><button onclick="send('watch',{code:room.value.trim()})">👀 观战</button></div></div>
 <div id="myRooms"></div>
 <div id="lobbyInfo" style="margin:16px 0 8px;font-weight:750">正在查找公共房…</div>
 <div class="roomList" id="publicRooms"></div>`
}
let lobbyTimer
function openLobby(){
 clearInterval(lobbyTimer)
 const root=$('playerLobby'),info=$('lobbyInfo'),list=$('publicRooms'),mine=$('myRooms')
 let pending=false,signature=''
 async function update(){
  if(!root.isConnected||root.hidden){clearInterval(lobbyTimer);return}
  if(pending||document.hidden)return
  pending=true
  try{
   const r=await (await fetch('/game',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({a:'account',action:'lobby'}),signal:AbortSignal.timeout(6000)})).json()
   if(!root.isConnected||root.hidden)return
   if(r.error){if(r.error.includes('失效'))home();else info.textContent=r.error;return}
   const live=r.public.filter(x=>x.playing).length
   info.textContent='公共房 · 准备中 '+(r.public.length-live)+' · 游戏中 '+live
   const next=JSON.stringify(r)
   if(next===signature)return
   signature=next
   mine.replaceChildren()
   const phases={wait:'准备中',think:'思考中',play:'绘画中',show:'揭晓中',done:'已结算'}
   for(const room of r.rooms){
    const card=document.createElement('div')
    card.className='bank row'
    const label=document.createElement('div')
    const title=document.createElement('b')
    title.textContent='房间 '+room.code+' · '+phases[room.phase]
    const detail=document.createElement('div')
    detail.style.fontSize='14px'
    detail.textContent=room.watching?'观战席 '+(room.seat+1):(room.seat+1)+' 号座位 · '+room.score+' 分'
    label.append(title,detail)
    const button=document.createElement('button')
    button.className='gold'
    button.textContent=room.watching?'返回观战':'返回对局'
    button.onclick=()=>{
     if(busy||session)return
     if(confirm('返回房间 '+room.code+'？其他设备或标签页上的原座位将断开。'))send('resume',{code:room.code,ticket:room.ticket})
    }
    card.append(label,button);mine.append(card)
   }
   list.replaceChildren()
   if(!r.public.length)list.innerHTML='<p>暂时没有公共房，创建一间邀请朋友吧。</p>'
   for(const x of r.public){
    const card=document.createElement('section')
    card.className='roomCard'+(x.playing?' live':'')
    const status=x.playing?'游戏中 · 第 '+x.cycle+'/'+x.rounds+' 轮':x.count===1?'等待玩家加入':'准备中 · '+x.ready+'/'+(x.count-1)+' 人就绪'
    card.innerHTML='<div class="row"><b>房间 '+esc(x.code)+'</b><small>'+status+'</small></div><p>房主 '+esc(x.host)+' · 玩家 '+x.count+'/12 · 观战 '+x.watching+'/4</p>'
    const actions=document.createElement('div')
    actions.className='row'
    if(r.rooms.some(y=>y.code===x.code))actions.textContent='已在房间，可从上方返回'
    else{
     const add=(label,action,disabled)=>{
      const button=document.createElement('button')
      button.textContent=label;button.disabled=disabled
      if(!disabled)button.className='gold'
      button.onclick=()=>{if(!busy&&!session)send(action,{code:x.code})}
      actions.append(button)
     }
     if(!x.playing)add(x.count>=12?'玩家已满':'加入房间','join',x.count>=12)
     add(x.watching>=4?'观战已满':'👀 观战','watch',x.watching>=4)
    }
    card.append(actions);list.append(card)
   }
  }catch{info.textContent='房间列表更新失败，稍后自动重试'}
  finally{pending=false}
 }
 $('refreshLobby').onclick=update
 update();lobbyTimer=setInterval(update,4000)
}
function visibilityControls(s){
 const title=s.public?'公共房 · 大厅可见':'私人房 · 仅凭房号加入'
 return '<div class="bank row"><b>'+title+'</b>'+(s.host?'<button onclick="send(\'visibility\',{public:'+(!s.public)+'})">切换为'+(s.public?'私人房':'公共房')+'</button>':'')+'</div>'
}
function readyControls(s,done){
 const others=s.players.filter(u=>!u[5])
 const ready=others.filter(u=>s.prepared.includes(u[4])).length
 const summary=others.length?'<p>已准备 '+ready+' / '+others.length+' 人 · 房主和观战者无需准备</p>':''
 if(!s.host){
  const mine=s.prepared.includes(s.players[s.me][4])
  return summary+'<button class="primary" onclick="send(\'ready\',{value:'+(!mine)+'})">'+(mine?'取消准备':'准备')+'</button>'+(mine?'<p>等待房主开始</p>':'')
 }
 const reason=!others.length&&!s.bot?'等待玩家加入':others.some(u=>!u[2])?'等待玩家重连':ready<others.length?'等待玩家准备':s.bot&&!s.online?'等待机器人连接':''
 return summary+'<button class="primary" '+(reason?'disabled':'')+' onclick="send(\'start\')">'+(reason||(done?'再来一局':'开始游戏'))+'</button>'
}
