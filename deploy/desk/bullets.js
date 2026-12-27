const bulletLayer=document.createElement('div')
bulletLayer.className='bulletLayer'
bulletLayer.setAttribute('aria-hidden','true')
let bulletRoom='',bulletSeq=0,bulletMuted=false,bulletLanes=[0,0,0]
try{bulletMuted=localStorage.getItem('hideBullets')==='1'}catch{}
function clearBullets(){
 bulletLayer.replaceChildren()
 bulletLanes=[0,0,0]
}
function displayBullet([id,name,text,commentary]){
 const span=document.createElement('span')
 span.textContent=name+' · '+text
 if(commentary)span.className='quip'
 bulletLayer.appendChild(span)
 const now=performance.now(),lane=bulletLanes.indexOf(Math.min(...bulletLanes))
 const delay=Math.max(0,bulletLanes[lane]-now)
 if(delay>6000){span.remove();return}
 const width=span.offsetWidth,distance=bulletLayer.clientWidth+width+8
 const speed=Math.max(95,bulletLayer.clientWidth/5)
 bulletLanes[lane]=now+delay+1000*(width+30)/speed
 span.style.top=(4+lane*30)+'px'
 const anim=span.animate([{transform:'translateX(0)'},{transform:'translateX(-'+distance+'px)'}],{duration:1000*distance/speed,delay})
 anim.onfinish=()=>span.remove()
}
function bulletView(s){
 const sheet=A.querySelector('.match .sheet')
 if(!sheet){clearBullets();return}
 if(bulletRoom!==s.key){bulletRoom=s.key;bulletSeq=0;clearBullets()}
 if(sheet!==bulletLayer.parentNode){
  sheet.appendChild(bulletLayer)
  const form=document.createElement('form')
  form.className='row bulletTools'
  form.innerHTML='<button type="button" aria-label="显示弹幕"></button>'+(s.watching?'':'<input aria-label="弹幕聊天" placeholder="发弹幕，不参与猜题" autocomplete="off" maxlength="40"><button>发弹幕</button>')
  const toggle=form.querySelector('button')
  if(!s.watching){
   const quick=$('quick')
   for(const button of quick.querySelectorAll('button'))button.type='button'
   toggle.after(quick)
   quick.addEventListener('keydown',e=>{
    if(e.key==='Escape'){quick.open=false;quick.querySelector('summary').focus()}
   })
   quick.addEventListener('click',e=>{
    if(e.target.closest('button')&&bulletMuted)toggle.click()
   })
  }
  function update(){
   toggle.textContent=bulletMuted?'弹幕关':'弹幕开'
   toggle.setAttribute('aria-pressed',String(!bulletMuted))
   if(bulletMuted)clearBullets()
  }
  toggle.onclick=()=>{
   bulletMuted=!bulletMuted;update()
   try{localStorage.setItem('hideBullets',bulletMuted?'1':'0')}catch{}
  }
  update()
  form.onsubmit=e=>{
   e.preventDefault()
   const input=form.querySelector('input')
   if(!input?.value.trim())return
   if(bulletMuted)toggle.click()
   send('bullet',{text:input.value.trim(),picture:state.picture})
   input.value=''
  }
  $('chat').after(form)
 }
 for(const item of s.bullets||[]){
  if(item[0]<=bulletSeq)continue
  bulletSeq=item[0]
  if(!bulletMuted&&!document.hidden)displayBullet(item)
 }
}
document.addEventListener('pointerdown',e=>{
 const quick=$('quick')
 if(quick?.open&&!quick.contains(e.target))quick.open=false
})
