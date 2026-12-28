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
    #playerPanel .accountBar{display:flex;align-items:center;gap:10px}
    #playerPanel .accountBar b{flex:1;min-width:0;text-align:left;white-space:nowrap;overflow:hidden;text-overflow:ellipsis}
    .accountBar button{flex:none;white-space:nowrap;min-height:44px}
    #accountGear{display:grid;place-items:center;width:44px;padding:0;background:#ffcf36}
    #accountGear svg{width:24px;height:24px;margin:0}
    #accountSettings{width:min(350px,90vw);padding:20px;text-align:left}
    #accountSettings .settingsHead{display:flex;justify-content:space-between;align-items:center}
    #accountSettings h2{margin:0;font-size:21px}
    #accountSettings small{display:block;margin:6px 0 16px;overflow-wrap:anywhere}
    #accountSettings>button{display:block;width:100%;min-height:44px;margin-top:12px}
    #accountSettings #signOut{background:#fff0ed;color:#ab3326}
   </style><div class="accountBar"><b></b>
    <button id="myStats" style="background:#eee7ff">我的战绩</button>
    <button id="accountGear" aria-label="账号设置" title="账号设置" aria-haspopup="dialog" aria-controls="accountSettings">
     <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linejoin="round" aria-hidden="true">
      <path d="M10 2h4l.5 2.5 1.8.8 2.2-1.2 2.4 2.4-1.2 2.2.8 1.8L22 11v2l-1.5.5-.8 1.8 1.2 2.2-2.4 2.4-2.2-1.2-1.8.8L14 22h-4l-.5-2.5-1.8-.8-2.2 1.2-2.4-2.4 1.2-2.2-.8-1.8L2 13v-2l1.5-.5.8-1.8-1.2-2.2 2.4-2.4 2.2 1.2 1.8-.8Z"/>
      <circle cx="12" cy="12" r="3.5"/>
     </svg>
    </button>
   </div>
   <dialog id="accountSettings" aria-labelledby="settingsTitle">
    <div class="settingsHead"><h2 id="settingsTitle">账号设置</h2><button id="closeAccount" aria-label="关闭账号设置">✕</button></div>
    <small id="accountInfo"></small>
    <button id="renamePlayer">修改昵称</button>
    <button id="changePassword">修改密码</button>
    <button id="signOut">退出登录</button>
   </dialog>`
   const settings=$('accountSettings')
   $('accountGear').onclick=()=>settings.showModal()
   $('closeAccount').onclick=()=>settings.close()
   function showName(){
    const label=panel.querySelector('b')
    label.textContent='你好，'+r.nickname
    label.title=r.nickname
    $('accountInfo').textContent=r.nickname+' · 账号 '+r.name
   }
   showName()
   onLogin(r)
   $('myStats').hidden=!stats
   if(stats)$('myStats').onclick=()=>stats(r.nickname)
   $('renamePlayer').onclick=()=>{
    settings.close()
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
   $('changePassword').onclick=()=>{settings.close();passwordDialog(r.name)}
   $('signOut').onclick=()=>{settings.close();request('logout')}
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
