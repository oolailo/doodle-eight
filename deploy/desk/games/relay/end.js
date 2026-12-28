function review(s){
 const chain=s.chain,visible=s.visible
 const line=chain[visible-1],name=i=>esc(s.players[i].nick)
 let html='<div id="frame" class="center"><small>第 '+(s.index+1)+' / '+s.players.length+' 条接龙 · 原题</small><h2>'+esc(chain[0].value)+'</h2>'
 if(visible>1){
  const art=visible%2===0?line:chain[visible-2]
  html+='<div class="caption">'+name(art.by)+' 画的是「'+esc(chain[visible-visible%2-2].value||'自由创作')+'」</div>'+
   (art.value?board('screen'):'<p>未交画</p>')
  if(visible%2)html+='<div class="caption">'+name(line.by)+' 猜「'+esc(line.value||'未作答')+'」</div>'
 }
 $('work').innerHTML=html+'</div>'
 if($('screen'))draw($('screen'),chain[visible%2?visible-2:visible-1].value)
 if(visible<chain.length)return
 const final=chain.at(-1).value
 if(!final)return
 const vote=document.createElement('div')
 vote.className='vote center'
 vote.innerHTML='<h2>原题「'+esc(chain[0].value)+'」 → 最终结果「'+esc(final||'未作答')+'」</h2>'
 $('work').append(vote)
 if(s.submitted){vote.insertAdjacentHTML('beforeend','<p>已提交，等待其他玩家。</p>');return}
 const options=document.createElement('div')
 options.className='row'
 for(const [label,value] of [['✓ 对',1],['✕ 错',-1]]){
  const b=document.createElement('button')
  b.textContent=label
  b.onclick=()=>act('submit',{value})
  options.append(b)
 }
 vote.append(options)
}
function gallery(s){
 const done=s.phase==='done',work=$('work')
 work.innerHTML='<h2>'+(done?'🏆 最佳画作':'选出最佳画作')+'</h2><p>'+(done?
  (s.winners.length?'最高票作品 · 共 '+s.winners.length+' 幅':'本局无人获票'):
  (s.submitted?'已投票，等待揭晓。':'每人一票，不可投给自己。点击画作即可放大。'))+'</p><div class="gallery" id="artList"></div>'
 for(const [c,chain] of s.chains.entries()){
  for(let i=1;i<chain.length;i+=2){
   const art=chain[i],key=c+'-'+i
   if(!art.value||done&&!s.winners.includes(key))continue
   const b=document.createElement('button')
   const title=s.players[art.by].nick+' · '+(chain[i-1].value||'自由创作')
   b.innerHTML=board('piece'+key)+esc(title)+(done?' · '+s.votes[key]+' 票':art.by===s.me?'（我）':'')
   $('artList').append(b);draw($('piece'+key),art.value)
   b.onclick=()=>{
    const dlg=document.createElement('dialog')
    dlg.style.width='min(92vw,680px)'
    dlg.innerHTML='<b>'+esc(title)+'</b>'+board('zoom')+'<div class="row"><button>关闭</button></div>'
    dlg.querySelector('button').onclick=()=>dlg.close()
    if(!done&&!s.submitted&&art.by!==s.me){
     const choose=document.createElement('button')
     choose.className='gold';choose.textContent='投给这幅'
     choose.onclick=()=>{if(current?.stamp===s.stamp)act('submit',{value:key});dlg.close()}
     dlg.querySelector('div').append(choose)
    }
    dlg.onclose=()=>dlg.remove()
    dlg.id='previewArt';document.body.append(dlg);dlg.showModal();draw($('zoom'),art.value)
   }
  }
 }
 if(!done&&!s.submitted){
  const skip=document.createElement('button');skip.textContent='本轮弃权'
  skip.onclick=()=>act('submit',{value:'skip'});work.append(skip)
 }
 work.insertAdjacentHTML('beforeend','<h2 style="margin-top:20px">接龙回顾</h2>')
 s.chains.forEach((chain,c)=>{
  const details=document.createElement('details')
  const [yes,no]=s.results[c]
  const result=!yes&&!no?'未计票':yes===no?'有争议':yes>no?'猜对了':'猜错了'
  details.innerHTML='<summary>'+(c+1)+' · '+esc(chain[0].value)+' → '+esc(chain.at(-1).value||'未作答')+' <span class="tag">'+result+' · 对 '+yes+' / 错 '+no+'</span></summary>'
  work.append(details)
  details.ontoggle=()=>{
   if(!details.open||details.childElementCount>1)return
   for(let i=2;i<chain.length;i+=2){
    const art=chain[i-1],guess=chain[i]
    const row=document.createElement('div')
    row.className='vote'
    row.innerHTML='<b>'+esc(s.players[art.by].nick)+' 画「'+esc(chain[i-2].value||'自由创作')+'」</b>'+
      (art.value?board('recap'+c+'_'+i):'<p>未交画</p>')+
      '<p>'+esc(s.players[guess.by].nick)+' 猜「'+esc(guess.value||'未作答')+'」</p>'
    details.append(row)
    if(art.value)draw(row.querySelector('canvas'),art.value)
   }
  }
 })
 if(done&&s.host)work.insertAdjacentHTML('beforeend','<button class="primary" onclick="act(\'again\')">再来一局</button>')
}
function display(data){
 const same=current&&current.code===data.code&&current.stamp===data.stamp&&current.phase===data.phase
 const s=same?{...current,...data}:data
 const changed=!same||s.submitted!==current.submitted||s.visible!==current.visible||s.host!==current.host&&s.phase==='done'
 current=s
 if(s.phase!=='wait'||!s.host)$('relaySettings')?.close()
 $('playerPanel').hidden=$('playerLobby').hidden=true
 const play=$('play')
 play.hidden=false
 const exit='<button id="exit">离开房间</button>'
 if(s.phase==='wait'){
  const markup=waiting(s)+exit
  if(play.dataset.last===markup)return
  play.dataset.last=markup;play.innerHTML=markup
  $('invite').onclick=showFriends
  if(s.host)$('editRelay').onclick=()=>openRelaySettings(current)
  $('start').onclick=()=>s.host?act('start'):act('ready',{ready:!s.players[s.me].ready})
 }else{
  play.dataset.last=''
  if(changed){
   $('previewArt')?.close()
   const stage={pending:'接龙进度',draw:'画图',guess:'猜词',review:'接龙回放',best:'最佳画作投票',done:'本局结束'}[s.phase]
   play.innerHTML='<div class="box"><div class="row"><b>'+stage+
    (['draw','guess'].includes(s.phase)?' · 第 '+(s.step+1)+'/'+s.steps+' 棒':'')+'</b><span id="time" class="tag"></span></div>'+
    '<div class="progress"><div id="progress"></div></div><div id="work"></div></div>'+exit
   if(s.phase==='review')review(s)
   else if(s.phase==='pending'){
    $('work').innerHTML=s.step===s.steps?
     '<div class="hero center"><h2>你的接龙已完成</h2><p>所有题目传完后，一起看回放。</p></div>':
     '<div class="hero center"><h2>已交给下一位</h2><p>等待上一位传来'+(s.step%2?'画作':'猜词')+'，收到后自动开始计时。</p></div>'
   }
   else if(s.phase==='best'||s.phase==='done')gallery(s)
   else{
    $('work').innerHTML=turn(s)
    if(!s.submitted){
     if(s.phase==='draw')drawing()
     else{
      if(s.prompt)draw($('guessBoard'),s.prompt)
      $('guessForm').onsubmit=e=>{e.preventDefault();act('submit',{value:$('guess').value.trim()})}
     }
    }
   }
   if(!same)window.scrollTo(0,0)
  }
  if(s.phase==='guess'&&$('guessHint')&&s.wordLength){
   const clue=[s.category,s.subcategory,s.wordLength+' 个字'].filter(Boolean).join(' · ')
   if($('guessHint').textContent!==clue)$('guessHint').textContent=clue
  }
  if(s.total){
   $('time').textContent='全房 '+s.count+'/'+s.total+' 棒'+(s.phase==='pending'?'':' · '+s.left+' 秒')
   $('progress').style.width=100*s.count/s.total+'%'
  }else{
  $('time').textContent=s.phase==='done'?s.players.length+' 人':s.count+'/'+s.players.length+' 已提交 · '+s.left+' 秒'
  $('progress').style.width=(s.phase==='done'?100:100*s.count/s.players.length)+'%'
  }
 }
 $('exit').onclick=()=>{if(['wait','done'].includes(current.phase)||confirm('暂离后计时继续，可从大厅返回。'))act('leave')}
}
$('type').onchange=()=>{$('list').replaceChildren();refresh()}
$('joinForm').onsubmit=e=>{e.preventDefault();act('join',{code:$('number').value})}
$('playerLobby').addEventListener('click',e=>{if(e.target.dataset.code)act('join',{code:e.target.dataset.code})})
playerPanel(openRelay)
setInterval(poll,1000)
setInterval(refresh,5000)
document.addEventListener('visibilitychange',()=>current?poll():refresh())
