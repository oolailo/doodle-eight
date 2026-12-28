function playerPanel(onLogin,stats){
 const panel=$('playerPanel'), lobby=$('playerLobby')
 let register=false
 function form(){
  panel.innerHTML=`<form style="max-width:360px;margin:auto;text-align:left">
   <h2>${register?'注册玩家账号':'玩家登录'}</h2>
   <p>${register?'账号名用于登录，其他玩家看到的是昵称。':'请使用账号名登录，修改昵称不影响登录。'}</p>
   <label>账号名<input name="username" required maxlength="10" autocomplete="username" placeholder="2–10 位汉字、字母、数字或下划线"></label>
   ${register?'<label style="display:block;margin-top:12px">游戏昵称<input name="nickname" required minlength="2" maxlength="10" autocomplete="nickname" placeholder="2–10 位汉字、字母、数字或下划线"></label>':''}
   <label style="display:block;margin-top:12px">密码<input name="password" type="password" required minlength="8" maxlength="128" autocomplete="${register?'new':'current'}-password" placeholder="至少 8 个字符"></label>
   ${register?'<label style="display:block;margin-top:12px">确认密码<input name="confirmPassword" type="password" required maxlength="128" autocomplete="new-password" placeholder="再次输入密码" aria-describedby="passwordHint"></label><div id="passwordHint" role="alert" style="color:#bd382c;font-size:14px"></div>':''}
   <button class="primary">${register?'注册并登录':'登录'}</button>
   <button type="button" style="display:block;margin:16px auto 0">${register?'已有账号，去登录':'没有账号？注册'}</button>
  </form>`
  const f=panel.querySelector('form')
  f.querySelector('[type=button]').onclick=()=>{register=!register;form()}
  const {username,password,confirmPassword}=f.elements
  function matches(){
   const mismatch=confirmPassword.value!==password.value
   $('passwordHint').textContent=mismatch?'两次输入的密码不一致，请重新确认。':''
   confirmPassword.setAttribute('aria-invalid',String(mismatch))
   return !mismatch
  }
  if(register){
   confirmPassword.onblur=()=>{if(confirmPassword.value)matches()}
   f.oninput=()=>{if($('passwordHint').textContent)matches()}
  }
  f.onsubmit=e=>{
   e.preventDefault()
   if(register&&!matches())return confirmPassword.focus()
   request(register?'register':'login',username.value,password.value,f.elements.nickname?.value)
  }
 }
 async function request(action,name,password,nickname){
  panel.inert=true
  $('msg').textContent=''
  try{
   const r=await (await fetch('/game',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({a:'account',action,name,password,nickname})})).json()
   if(!panel.isConnected)return
   if(r.error)throw Error(r.error)
   lobby.hidden=!r.name
   if(!r.name)return form()
   panel.innerHTML=`<style>
    #playerPanel .accountBar{display:grid;grid-template-columns:minmax(0,1fr) auto auto;align-items:center;gap:12px}
    #playerPanel .accountBar b{width:auto;min-width:0;text-align:left;white-space:nowrap;overflow:hidden;text-overflow:ellipsis}
    .accountActions{display:flex;gap:10px}
    .accountBar button{white-space:nowrap;min-height:40px}
    @media(max-width:740px){
     #playerPanel .accountBar{grid-template-columns:minmax(0,1fr) auto;gap:12px 8px}
     .accountBar #signOut{grid-column:2;grid-row:1}
     .accountActions{grid-column:1/-1;grid-row:2;gap:8px}
     .accountActions button{flex:1 1 0;min-width:0}
     #playerPanel .accountBar button{font-size:clamp(13px,3.7vw,15px);padding:8px 4px}
     #playerPanel #signOut{padding-inline:10px}
    }
   </style><div class="accountBar"><b></b><div class="accountActions">
    <button id="renamePlayer">修改昵称</button><button id="changePassword">修改密码</button>
    <button id="myStats" style="background:#eee7ff">我的战绩</button>
   </div><button id="signOut">退出登录</button></div>`
   function showName(){
    const label=panel.querySelector('b')
    label.textContent='你好，'+r.nickname
    label.title=r.nickname
   }
   showName()
   onLogin(r)
   $('myStats').hidden=!stats
   if(stats)$('myStats').onclick=()=>stats(r.nickname)
   $('renamePlayer').onclick=()=>{
    const modal=document.createElement('dialog')
    modal.innerHTML='<form><h2>修改昵称</h2><small></small><label style="display:block">游戏昵称<input name="nickname" autocomplete="nickname" required minlength="2" maxlength="10"></label><p>2–10 位汉字、字母、数字或下划线。新昵称将在下次入房时使用。</p><div role="alert" style="color:#bd382c"></div><button type="button">取消</button> <button style="background:#ffcf36">保存昵称</button></form>'
    const f=modal.querySelector('form'),input=f.elements.nickname
    modal.querySelector('small').textContent='登录账号：'+r.name
    input.value=r.nickname
    f.querySelector('button').onclick=()=>modal.close()
    modal.onclose=()=>modal.remove()
    f.onsubmit=async e=>{
     e.preventDefault()
     f.inert=true
     try{
      const data=await (await fetch('/game',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({a:'account',action:'rename',nickname:input.value.trim()})})).json()
      if(data.error)throw Error(data.error)
      r.nickname=data.nickname
      showName()
      modal.close()
     }catch(err){f.querySelector('[role=alert]').textContent=err.message}
     finally{f.inert=false}
    }
    document.body.appendChild(modal);modal.showModal();input.select()
   }
   $('changePassword').onclick=()=>passwordDialog(r.name)
   $('signOut').onclick=()=>request('logout')
  }catch(e){
   if(action==='status')form()
   $('msg').textContent=e.message
  }finally{panel.inert=false}
 }
 request('status')
}
function passwordDialog(name){
 const modal=document.createElement('dialog')
 modal.setAttribute('aria-labelledby','passwordTitle')
 modal.innerHTML=`<form style="text-align:left">
  <h2 id="passwordTitle">修改密码</h2>
  <input name="username" autocomplete="username" readonly hidden>
  <p>修改成功后，当前浏览器保持登录，其他设备需重新登录。</p>
  <label>当前密码<input type="password" name="password" autocomplete="current-password" required maxlength="128"></label>
  <label>新密码<input type="password" name="newPassword" autocomplete="new-password" required minlength="8" maxlength="128" placeholder="8–128 个字符"></label>
  <label>确认新密码<input type="password" name="confirmPassword" autocomplete="new-password" required maxlength="128" placeholder="再次输入新密码"></label>
  <p role="alert" style="color:#b12b27"></p>
  <div class="row"><button type="button">取消</button><button type="submit" style="background:#ffcf36">保存密码</button></div>
 </form>`
 const form=modal.querySelector('form'),error=form.querySelector('[role=alert]')
 const {username,password,newPassword,confirmPassword}=form.elements
 username.value=name
 form.querySelector('button').onclick=()=>modal.close()
 form.oninput=()=>error.textContent=''
 modal.oncancel=e=>{if(form.inert)e.preventDefault()}
 modal.onclose=()=>{form.reset();modal.remove()}
 form.onsubmit=async e=>{
  e.preventDefault()
  if(form.inert)return
  if(newPassword.value!==confirmPassword.value){
   error.textContent='两次输入的新密码不一致'
   return confirmPassword.focus()
  }
  if(newPassword.value===password.value||!newPassword.value.trim()){
   error.textContent='新密码不能全为空格，也不能与当前密码相同'
   return newPassword.focus()
  }
  form.inert=true
  error.textContent='正在保存…'
  try{
   const r=await (await fetch('/game',{method:'POST',headers:{'Content-Type':'application/json'},
    body:JSON.stringify({a:'account',action:'password',password:password.value,newPassword:newPassword.value,
      confirmPassword:confirmPassword.value}),signal:AbortSignal.timeout(12000)})).json()
   if(!r.ok){error.textContent=r.error||'修改失败，请重试';return}
   modal.close()
   $('msg').textContent='密码已修改，其他设备需重新登录。'
  }catch{error.textContent='未收到修改结果，请刷新页面确认登录状态。'}
  finally{form.inert=false}
 }
 document.body.append(modal);modal.showModal();password.focus()
}
