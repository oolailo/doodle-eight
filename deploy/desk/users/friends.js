async function friendRequest(cmd='list',data={}){
 const r=await (await fetch('/game',{method:'POST',headers:{'Content-Type':'application/json'},
  body:JSON.stringify({a:'account',action:'friends',cmd,atHome:!!friendContext().atHome,...data}),signal:AbortSignal.timeout(8000)})).json()
 if(r.error)throw Error(r.error)
 return data.badgeOnly?r.count:r.friends
}
function friendBadge(button,rows){
 const count=typeof rows==='number'?rows:rows.filter(f=>f.accepted?f.rooms.some(x=>x.invited):f.incoming).length
 if(button)button.textContent='好友清单'+(count?' · '+count+' 条消息':'')
}
function showFriends(){
 const {session,watching,enterRoom}=friendContext()
 const modal=document.createElement('dialog')
 modal.style.cssText='width:min(94vw,460px);max-height:85dvh;overflow:auto;text-align:left'
 modal.innerHTML=`<style>
 .friendRow{display:flex;flex-wrap:wrap;align-items:center;gap:8px;padding:10px 0;border-bottom:1px solid #dedbe9}
 .friendRow span{flex:1;min-width:110px;overflow-wrap:anywhere}
 .friendRow button{font-size:14px;padding:7px 10px}
 .friendRow input{flex:1;min-width:0}
 </style><div class="row"><b>好友清单</b><button>关闭</button></div>
 <form class="friendRow"><input required maxlength="10" minlength="2" aria-label="好友昵称" placeholder="输入完整昵称"><button style="background:#ffcf36">添加好友</button></form>
 <small role="status">正在加载…</small><section></section>`
 const list=modal.querySelector('section'),note=modal.querySelector('small'),input=modal.querySelector('input')
 let loading=false,signature
 function draw(rows){
  friendBadge($('friendButton'),rows)
  const next=JSON.stringify(rows)
  if(signature===next)return
  signature=next
  list.replaceChildren()
  if(!rows.length)list.textContent='还没有好友，输入昵称发送申请吧。'
  function row(label){
   const el=document.createElement('div')
   el.className='friendRow'
   const span=document.createElement('span')
   span.textContent=label
   el.append(span);list.append(el)
   return (text,click,color)=>{
    const b=document.createElement('button')
    b.textContent=text;b.onclick=click
    if(color)b.style.background=color
    el.append(b)
   }
  }
  for(const f of rows){
   const data={id:f.id}
   if(!f.accepted){
    const button=row(f.nickname+(f.incoming?' · 申请加你为好友':' · 等待同意'))
    if(f.incoming)button('同意',()=>update('accept',data),'#d4f7e4')
    button(f.incoming?'拒绝':'撤回',()=>update('remove',data))
    continue
   }
   const here=f.rooms.some(x=>session&&x.game===(session.game||'draw')&&x.code===session.code)
   const button=row(f.nickname+' · '+(here?'同一房间':f.rooms.length?'在房间':f.online?'大厅在线':'离线'))
   if(session&&!watching&&!here)button('邀请',()=>update('invite',{...data,...session},'邀请已发送，60 秒内有效'),'#ffcf36')
   button('删除',()=>{if(confirm('解除与 '+f.nickname+' 的好友关系？'))update('remove',data)})
   for(const x of f.rooms){
    const follow=row((x.invited?'邀请你加入 · ':'')+x.gameName+' · '+x.title+(x.private?'（私）':'')+' · '+(x.watching?'观战中':x.playing?'游戏中':'准备中'))
    if(session)continue
    function enter(action){
     if(session)return
     modal.close()
     enterRoom(action,x)
    }
    if(!x.playing&&!x.full)follow('跟随加入',()=>enter('join'),'#ffcf36')
    if(x.game==='draw')follow('观战',()=>enter('watch'))
   }
  }
 }
 async function update(cmd='list',data={},message=''){
  if(loading)return
  loading=true
  try{
   const rows=await friendRequest(cmd,data)
   if(!modal.open)return
   draw(rows)
   if(cmd==='add')input.value=''
   note.textContent=message||'好友可查看在线状态并跟随你进入私人房。'
  }catch(e){note.textContent=e.message}
  finally{loading=false}
 }
 modal.querySelector('button').onclick=()=>modal.close()
 modal.querySelector('form').onsubmit=e=>{
  e.preventDefault()
  update('add',{nickname:input.value.trim()},'申请已发送')
 }
 document.body.append(modal);modal.showModal()
 const timer=setInterval(()=>{if(!document.hidden)update()},5000)
 modal.onclose=()=>{clearInterval(timer);modal.remove()}
 update()
}
