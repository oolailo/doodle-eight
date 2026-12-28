// Keep the canvas and the focused answer form inside the visible keyboard viewport.
function setupAnswerViewport(){
 const viewport=window.visualViewport
 const mobile=matchMedia('(pointer:coarse), (max-width:600px), (max-width:960px) and (max-height:600px)')
 let current=null,frame=0,baseline=innerHeight,lastWidth=innerWidth
 function sync(){
  frame=0
  const input=document.activeElement
  const width=viewport?.width||innerWidth,height=viewport?.height||innerHeight
  const focused=input?.id==='answer'&&mobile.matches
  if(Math.abs(innerWidth-lastWidth)>90){
   lastWidth=innerWidth
   baseline=innerHeight
  }
  // iOS can dismiss the keyboard without blurring the input.
  if(!focused)baseline=innerHeight
  const shrink=Math.max(baseline,innerHeight)-height
  const keyboardOpen=shrink>(current?70:105)&&(viewport?.scale||1)<1.15
  const match=focused&&keyboardOpen?input.closest('.match'):null
  if(current&&current!==match){
   current.classList.remove('answerMode','answerWide')
   current=null
   document.documentElement.classList.remove('answerLocked')
   A.style.removeProperty('min-height')
  }
  if(!match)return
  if(!current){
   current=match
   A.style.minHeight=A.offsetHeight+'px'
   document.documentElement.classList.add('answerLocked')
   match.classList.add('answerMode')
   match.querySelector('aside').scrollTop=0
  }
  match.classList.toggle('answerWide',width>=490&&width>height)
  match.style.setProperty('--visible-width',width+'px')
  match.style.setProperty('--visible-height',height+'px')
  match.style.setProperty('--visible-x',(viewport?.offsetLeft||0)+'px')
  match.style.setProperty('--visible-y',(viewport?.offsetTop||0)+'px')
 }
 function schedule(){
  if(!frame)frame=requestAnimationFrame(sync)
 }
 let checkKeyboard
 document.addEventListener('focusin',e=>{
  if(e.target.id!=='answer'||!mobile.matches)return
  sync()
  clearInterval(checkKeyboard)
  checkKeyboard=setInterval(()=>{
   if(document.activeElement!==e.target)clearInterval(checkKeyboard)
   schedule()
  },350)
 })
 document.addEventListener('focusout',e=>{if(e.target.id==='answer')schedule()})
 window.addEventListener('pageshow',schedule)
 // Removing the input on a correct guess does not always emit blur.
 new MutationObserver(()=>{if(current&&!current.contains(document.activeElement))schedule()})
  .observe(A,{childList:true,subtree:true})
 for(const target of [window,viewport]){
  target?.addEventListener('resize',schedule)
  target?.addEventListener('scroll',schedule,{passive:true})
 }
 document.addEventListener('pointerdown',e=>{
  if(current&&e.target.closest('#control form button'))e.preventDefault()
 })
}
setupAnswerViewport()
