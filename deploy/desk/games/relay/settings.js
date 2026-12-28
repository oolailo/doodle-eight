function roomSummary(s){
 const selected=!s.cats.length?'所选分类已停用，请房主重新设置':
  s.cats.length===s.available.length?'全部混合（'+s.cats.length+' 类）':s.cats.join('、')
 return '<div class="roomSummary"><div class="row"><b>画图 '+s.draw+' 秒 · 猜词 '+s.guess+' 秒</b>'+
  (s.host?'<button id="editRelay">⚙ 房间设置</button>':'<small>房主设置</small>')+
  '</div><p>题库 · '+esc(selected)+'</p><p>'+mixText(s.difficulty)+'</p></div>'
}
function openRelaySettings(s){
 if(!s.host||s.phase!=='wait'||$('relaySettings'))return
 const modal=document.createElement('dialog')
 modal.id='relaySettings'
 modal.setAttribute('aria-labelledby','relaySettingsTitle')
 const times=key=>s.times[key].map(v=>'<option value="'+v+'" '+(v===s[key]?'selected':'')+'>'+v+' 秒</option>').join('')
 modal.innerHTML=`<form>
  <div class="row"><h2 id="relaySettingsTitle">房间设置</h2><button type="button" aria-label="取消修改">取消</button></div>
  <div class="relayTimes">
   <label>画图时间<select name="draw">${times('draw')}</select></label>
   <label>猜词时间<select name="guess">${times('guess')}</select></label>
  </div>
  <h3>题目难度</h3>
  <div class="row"><small>简单</small><small>困难</small></div>
  <input id="mixRange" type="range" min="0" max="100" step="1" value="${s.difficulty}" aria-label="题目难度">
  <div id="mixColors"><i style="background:#26a879"></i><i style="background:#ffbd32"></i><i style="background:#ed6969"></i></div>
  <b id="ratio"></b><br><small>按开局人数取整，只影响每条接龙的原题。</small>
  <h3 id="catCount"></h3>
  <div id="categories"></div>
  <p id="settingsError" role="alert"></p>
  <button class="primary" id="saveRelay">保存设置</button>
 </form>`
 const form=modal.querySelector('form'),chosen=new Set(s.cats)
 form.querySelector('button').onclick=()=>modal.close()
 modal.onclose=()=>modal.remove()
 document.body.append(modal)
 const range=$('mixRange')
 range.oninput=()=>{
  $('ratio').textContent=mixText(+range.value)
  range.setAttribute('aria-valuetext',$('ratio').textContent)
  $('mixColors').style.gridTemplateColumns=splitMix(+range.value).map(n=>n+'fr').join(' ')
 }
 range.oninput()
 function update(){
  const all=chosen.size===s.available.length
  $('catCount').textContent='题库分类 · 已选 '+chosen.size+' 类，可多选'
  for(const [i,b] of [...$('categories').children].entries())
   b.setAttribute('aria-pressed',i===0?all:!all&&chosen.has(s.available[i-1]))
 }
 for(const [i,c] of ['全部混合',...s.available].entries()){
  const b=document.createElement('button')
  b.type='button';b.textContent=c
  b.onclick=()=>{
   $('settingsError').textContent=''
   if(!i)s.available.forEach(x=>chosen.add(x))
   else if(chosen.size===s.available.length){chosen.clear();chosen.add(c)}
   else if(!chosen.has(c))chosen.add(c)
   else if(chosen.size>1)chosen.delete(c)
   else $('settingsError').textContent='请至少保留一个分类'
   update()
  }
  $('categories').append(b)
 }
 update()
 form.onsubmit=e=>{
  e.preventDefault()
  if(pending)return
  if(!chosen.size){$('settingsError').textContent='请选择题库分类';return}
  $('saveRelay').disabled=true
  $('settingsError').textContent=''
  act('settings',{draw:+form.elements.draw.value,guess:+form.elements.guess.value,
   difficulty:+range.value,cats:[...chosen]})
 }
 modal.showModal()
}
