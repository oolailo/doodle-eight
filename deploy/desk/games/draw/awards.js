let recap=null,artLines=null,awardPage=0,awardTimer=0,paused=false
function clearAwards(){
 clearTimeout(awardTimer)
 if($('awards').open)$('awards').close()
 recap=artLines=null
}
function openAwards(){
 if(!recap)return
 awardPage=0;paused=matchMedia('(prefers-reduced-motion: reduce)').matches
 if(!$('awards').open)$('awards').showModal()
 displayAward()
}
function awardPages(){return 2+(recap?.best?.works.length||1)}
function scheduleAward(){
 clearTimeout(awardTimer)
 $('awardPause').textContent=paused?'▶ 播放':'Ⅱ 暂停'
 if(!paused&&$('awards').open)awardTimer=setTimeout(()=>{awardPage=(awardPage+1)%awardPages();displayAward()},awardPage===0?8500:6000)
}
function stepAward(n){paused=true;awardPage=(awardPage+n+awardPages())%awardPages();displayAward()}
function toggleAward(){paused=!paused;scheduleAward()}
function displayAward(){
 const {rows,best,rounds}=recap,body=$('awardBody')
 $('awardCount').textContent='派对游戏 · 本局颁奖　'+(awardPage+1)+' / '+awardPages()
 $('awardMeter').innerHTML=Array.from({length:awardPages()},(_,i)=>i).map(i=>'<i class="'+(i===awardPage?'on':'')+'"></i>').join('')
 let page=''
 if(awardPage===0){
  let place=0
  page='<h2>🏆 全场排行榜</h2><p>'+rounds+' 轮 · '+rows.length+' 位玩家 · 同分并列</p><table><thead><tr><th style="width:13%">名次</th><th style="width:39%">玩家</th><th>猜题</th><th>作画</th><th>总分</th></tr></thead><tbody>'+rows.map(([n,total,g,d],i)=>{
   if(!i||rows[i-1][1]!==total)place=i+1
   return '<tr><td>'+(['🥇','🥈','🥉'][place-1]||place)+'</td><td>'+esc(n)+'</td><td>'+g+'</td><td>'+d+'</td><td>'+total+'</td></tr>'
  }).join('')+'</tbody></table>'
 }else if(awardPage===1){
  const high=Math.max(...rows.map(x=>x[2]))
  page='<div class="badge">🎯</div><h2>猜题能手</h2>'+(high?'<p>本局猜题最高分 · '+high+' 分</p>'+rows.filter(x=>x[2]===high).map(x=>'<div class="name">'+esc(x[0])+'</div><p>猜中 '+x[4]+' 题</p>').join(''):'<p>本局无人猜中，称号暂时空缺</p>')
 }else if(best){
  const work=best.works[awardPage-2]
  const position=best.works.length>1?' · 并列作品 '+(awardPage-1)+' / '+best.works.length:''
  page='<div><h2>🎨 人气画师</h2><div class="name">'+esc(work.name)+'</div><p>单幅最高 👍 '+best.likes+' 赞'+position+'</p><b>《'+esc(work.word)+'》</b><p>第 '+work.cycle+' 轮第 '+work.turn+' 幅</p></div><canvas id="awardArt" width="1000" height="600" aria-label="获赞最高的画作"></canvas>'
 }else page='<div class="badge">🎨</div><h2>人气画师</h2><p>本局没有获赞作品</p><p>下次遇到喜欢的画，记得点个赞！</p>'
 body.innerHTML='<section class="'+(awardPage>=2&&best?'gallery':'')+'">'+page+'</section>'
 body.scrollTop=0
 if($('awardArt')&&artLines){
  const saved=ctx
  try{ctx=$('awardArt').getContext('2d');artLines[awardPage-2].forEach(paint)}finally{ctx=saved}
 }
 scheduleAward()
}
$('awards').addEventListener('close',()=>{if(!$('awards').open)clearTimeout(awardTimer)})
$('awardBody').addEventListener('pointerdown',()=>{paused=true;scheduleAward()})
$('awardBody').addEventListener('wheel',()=>{paused=true;scheduleAward()},{passive:true})
