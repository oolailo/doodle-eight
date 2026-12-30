function lobbyMarkup(){
 return `<style>
 #playerLobby{text-align:left;margin-top:16px}
 #playerLobby .row{flex-wrap:wrap}
 #playerLobby button{font-size:14px;padding:8px 12px}
 #playerLobby .gold{background:#ffcf36}
 #playerLobby .row input{width:90px;min-width:84px}
 #joinCode summary{cursor:pointer;font-weight:700;padding:10px 0;color:#6246b3}
 #joinCode[open] .row{gap:7px;padding-bottom:4px}
 #joinCode #room{flex:1;min-width:72px}
 #joinCode .row button{padding-inline:8px}
 .roomList{display:grid;grid-template-columns:repeat(auto-fit,minmax(min(100%,290px),1fr));gap:12px}
 .roomCard{padding:14px;background:#fff;border:2px solid;border-radius:16px;box-shadow:2px 3px #242333}
 .roomCard p{margin:9px 0}
 .roomCard small{border-radius:20px;background:#d4f7e4;padding:4px 9px;font-weight:700}
 .roomCard.live small{background:#ffe3ce}
 #playerLobby button:disabled,.primary:disabled{opacity:.58;box-shadow:none;cursor:default}
 #app:has(#playerLobby:not([hidden]))>svg{max-width:280px}
 </style>
 <div class="row"><h2>你画我猜</h2><a href="/">切换游戏</a><button id="friendButton" onclick="showFriends()">好友清单</button><button id="refreshLobby">刷新房间</button></div>
 <div class="bank"><div class="row"><select id="newRoomType" aria-label="房间类型"><option value="public">公共房</option><option value="private">私人房</option></select><button class="gold" onclick="send('create',{public:$('newRoomType').value==='public'})">＋ 创建房间</button></div>
 <details id="joinCode"><summary>房号加入</summary>
 <div class="row"><input id=room aria-label="六位房号" inputmode=numeric maxlength=6 placeholder="六位房号"><button onclick="send('join',{code:room.value.trim()})">加入</button><button onclick="send('watch',{code:room.value.trim()})">👀 观战</button></div></details></div>
 <div id="myRooms"></div>
 <input type="search" id="findRoom" style="width:100%" placeholder="搜索公共房的房主昵称或房间名" aria-label="搜索房主或房间名">
 <p id="noRooms" hidden>没有匹配的公共房</p>
 <div id="lobbyInfo" style="margin:16px 0 8px;font-weight:750">正在查找公共房…</div>
 <div class="roomList" id="publicRooms"></div>`
}
function friendContext(){
 return {session,watching:state?.watching,enterRoom(action,room){
  if(!session&&['relay','who'].includes(room.game)){
   sessionStorage.setItem('party.follow',JSON.stringify({game:room.game,code:room.code,action,time:Date.now()}))
   return location.assign('/?game='+room.game)
  }
  if(!busy&&!session&&room.game==='draw')send(action,{code:room.code})
 }}
}
function drawLobby(profile){
 $('joinCode').open=!!$('room').value
 openLobby()
 const raw=sessionStorage.getItem('party.follow')
 if(!raw)return
 sessionStorage.removeItem('party.follow')
 let follow
 try{follow=JSON.parse(raw)}catch{return}
 if(follow?.game!=='draw'||!['join','watch'].includes(follow.action)||
    !/^\d{6}$/.test(follow.code)||!(Date.now()-follow.time<60000))return
 if(profile.rooms?.some(r=>r.game==='draw'&&r.code===follow.code))return
 send(follow.action,{code:follow.code})
}
let lobbyTimer
function openLobby(){
 clearInterval(lobbyTimer)
 const root=$('playerLobby'),info=$('lobbyInfo'),list=$('publicRooms'),mine=$('myRooms')
 const type=$('newRoomType')
 let pending=false,signature='',nextCheck=0,revision=0
 function switchList(){
  revision++
  pending=false
  signature=''
  list.replaceChildren()
  $('noRooms').hidden=true
  const label=type.value==='private'?'好友所在的私人房':'公共房'
  info.textContent='正在查找'+label+'…'
  $('findRoom').placeholder=type.value==='private'?'搜索房主、房间名或好友昵称':'搜索公共房的房主昵称或房间名'
  $('findRoom').value=''
  $('noRooms').textContent='没有匹配的'+label
  update()
 }
 type.onchange=switchList
 function filterRooms(){
  const q=$('findRoom').value.trim().toLowerCase()
  const cards=[...list.querySelectorAll('.roomCard')]
  for(const card of cards)card.hidden=!card.dataset.search.includes(q)
  $('noRooms').hidden=!cards.length||cards.some(card=>!card.hidden)
 }
 $('findRoom').oninput=filterRooms
 async function update(){
  if(!root.isConnected||root.hidden){clearInterval(lobbyTimer);return}
  if(pending||document.hidden)return
  pending=true
  const version=revision,mode=type.value
  try{
   const r=await (await fetch('/game',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({a:'account',action:'lobby',type:mode}),signal:AbortSignal.timeout(8000)})).json()
   if(version!==revision||!root.isConnected||root.hidden)return
   if(r.error){if(r.error.includes('失效'))home();else info.textContent=r.error;return}
   if(Date.now()>nextCheck){
    nextCheck=Date.now()+10000
    const button=$('friendButton')
    friendRequest('list',{badgeOnly:true}).then(count=>friendBadge(button,count)).catch(()=>{})
   }
   const rows=r[mode],live=rows.filter(x=>x.playing).length
   info.textContent=(mode==='private'?'好友所在的私人房':'公共房')+' · 准备中 '+(rows.length-live)+' · 游戏中 '+live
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
    title.textContent=room.title+' · '+room.code+' · '+phases[room.phase]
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
   if(!rows.length)list.innerHTML=mode==='private'?'<p>暂时没有好友在私人房。也可以展开「房号加入」输入房号。</p>':'<p>暂时没有公共房，创建一间邀请朋友吧。</p>'
   for(const x of rows){
    const card=document.createElement('section')
    card.className='roomCard'+(x.playing?' live':'')
    const status=x.playing?'游戏中 · 第 '+x.cycle+'/'+x.rounds+' 轮':x.count===1?'等待玩家加入':'准备中 · '+x.ready+'/'+(x.count-1)+' 人就绪'
    card.dataset.search=[x.title,x.host,...x.friends].join('\n').toLowerCase()
    card.innerHTML='<div class="row"><b style="overflow-wrap:anywhere">'+esc(x.title)+'</b><small>'+status+'</small></div><p>'+esc(x.code)+' · 房主 '+esc(x.host)+' · 玩家 '+x.count+'/12 · 观战 '+x.watching+'/4</p>'
    if(x.friends.length){
     const label=document.createElement('p')
     label.textContent='好友在房间内 · '+x.friends.join('、')
     label.style.color='#6246b3'
     card.append(label)
    }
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
   filterRooms()
  }catch{if(version===revision)info.textContent='房间列表更新失败，稍后自动重试'}
  finally{if(version===revision)pending=false}
 }
 $('refreshLobby').onclick=update
 switchList();lobbyTimer=setInterval(update,4000)
}
function visibilityControls(s){
 const title=s.public?'公共房 · 大厅可见':'私人房 · 好友可跟随'
 return '<div class="bank row" style="flex-wrap:wrap"><b>'+title+'</b><button onclick="showFriends()">邀请好友</button>'+(s.host?'<button onclick="renameRoom()">修改房间名</button><button onclick="send(\'visibility\',{public:'+(!s.public)+'})">切换为'+(s.public?'私人房':'公共房')+'</button>':'')+'</div>'
}
function renameRoom(){
 if(!state?.host||$('roomEditor'))return
 const key=state.key,modal=document.createElement('dialog')
 modal.id='roomEditor'
 modal.setAttribute('aria-labelledby','roomEditorTitle')
 modal.innerHTML=`<form style="text-align:left">
  <h2 id="roomEditorTitle">修改房间名</h2>
  <label>房间名<input name="title" autocomplete="off" placeholder="输入 1–20 个字符" style="display:block;width:100%;font-size:16px;margin-top:6px"></label>
  <p role="alert" style="color:#b12b27"></p>
  <div class="row"><button type="button">取消</button><button type="submit" style="background:#ffcf36">保存</button></div>
 </form>`
 const form=modal.querySelector('form'),input=form.elements.title
 const message=form.querySelector('p'),save=form.querySelector('[type=submit]')
 input.value=state.title
 form.querySelector('[type=button]').onclick=()=>modal.close()
 modal.onclose=()=>modal.remove()
 modal.finish=error=>{
  if(!error)return modal.close()
  save.disabled=false
  input.readOnly=false
  message.textContent=error
 }
 form.onsubmit=e=>{
  e.preventDefault()
  if(save.disabled)return
  const title=input.value.trim()
  if(!title||[...title].length>20)return modal.finish('房间名需为 1–20 个字符')
  if(state?.key!==key||!state.host)return modal.finish('房主已变化，请关闭窗口')
  if(title===state.title)return modal.finish('请输入新的房间名')
  if(failures)return modal.finish('正在重连，请稍后再试')
  save.disabled=input.readOnly=true
  message.textContent='正在保存…'
  send('room_title',{title})
 }
 document.body.appendChild(modal)
 modal.showModal()
 input.select()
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
