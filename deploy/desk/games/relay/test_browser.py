"""Local headless browser smoke test with simulated game responses. Pass a Chromium executable."""
from pathlib import Path
import json, sys, tempfile, subprocess, ast
base=Path(__file__).resolve().parents[2]
server=json.loads((base.parent/'release.json').read_text(encoding='utf8'))['game']
page=ast.literal_eval(next(x for x in server.splitlines() if x.startswith('RELAY_PAGE='))[11:-9])
fixture="""
window.fetch=async(_,opt)=>{
 const body=JSON.parse(opt.body)
 const data=body.action==='status'?{name:'player',nickname:'画家',rooms:[]}:
  body.action==='friends'?{count:0}:{rooms:[],public:[]}
 return {json:async()=>data}
}
window.onerror=msg=>document.body.dataset.failure=msg
"""
test="""
setTimeout(()=>{
 try{
 function check(x,msg){if(!x)throw Error(msg)}
 function fits(){check(document.documentElement.scrollWidth<=innerWidth+1,'overflow '+innerWidth+' '+document.documentElement.scrollWidth)}
 check(profile?.nickname==='画家'&&!$('playerLobby').hidden,'login')
 fits()
 const base={code:'123456',title:'画家的接龙',players:['甲','乙','丙','丁'].map((nick,i)=>({nick,id:'p'+i,seat:i,face:3-i,online:true,ready:true})),
   draw:90,guess:30,difficulty:50,cats:['成语','自然','动物'],available:['成语','自然','动物'],times:{draw:[60,90,120],guess:[15,30,60]},
   host:true,hostIndex:0,me:0,steps:4,count:0,left:90,step:0,index:0}
 const stage=(phase,data)=>display({...base,phase,stamp:phase,...data})
 stage('wait',{players:Array.from({length:12},(_,i)=>({nick:'玩家'+i,seat:i,face:i,id:'p'+i,online:true,ready:true}))})
 check(document.querySelectorAll('.seat.active').length===12,'full room');fits()
 stage('wait',{});check(!$('start').disabled,'start');fits()
 document.querySelector('[data-seat="1"]').click()
 check($('relayFriend')&&$('relayMove')&&$('memberDialog').textContent.includes('乙'),'member actions')
 $('closeMember').click()
 stage('wait',{swap:{id:'test',incoming:true,nick:'乙'}})
 check($('acceptSeat')&&$('cancelSeat'),'swap reply')
 stage('wait',{});check(!$('acceptSeat'),'swap expired')
 $('editRelay').click()
 const modal=$('relaySettings'),form=modal.querySelector('form')
 check(modal.open&&modal.scrollWidth<=modal.clientWidth+1,'settings layout')
 form.elements.draw.value='120';form.elements.guess.value='15'
 $('mixRange').value='100';$('mixRange').oninput()
 check($('ratio').textContent.includes('困难 100%'),'difficulty')
 $('categories').children[1].click();$('categories').children[3].click()
 const saved=act
 let settings
 act=(action,d)=>{if(action==='settings')settings=d}
 form.requestSubmit()
 check(settings.cats.join()==='成语,动物'&&settings.difficulty===100&&settings.draw===120&&settings.guess===15,'settings save')
 act=saved;modal.close()
 stage('wait',{...settings,host:false})
 check(!$('editRelay')&&$('play').textContent.includes('120 秒'),'member preview')
 stage('draw',{prompt:'长颈鹿'});fits()
 $('roomMembers').click()
 $('memberDialog').querySelector('[data-seat="1"]').click()
 check($('relayFriend')&&!$('relayMove'),'in game friend')
 $('closeMember').click()
 const c=$('board')
 c.setPointerCapture=()=>{}
 const pos=c.getBoundingClientRect()
 for(const [type,x] of [['pointerdown',15],['pointermove',70],['pointerup',70]])
  c.dispatchEvent(new PointerEvent(type,{pointerId:1,clientX:pos.left+x,clientY:pos.top+x,button:0}))
 const calls=[]
 act=(a,d)=>calls.push(d.value)
 check($('palette').children.length===19,'palette')
 const clickTool=k=>document.querySelector('[data-tool="'+k+'"]').click()
 const drag=()=>{for(const [type,x] of [['pointerdown',85],['pointermove',130],['pointerup',130]])
  c.dispatchEvent(new PointerEvent(type,{pointerId:1,clientX:pos.left+x,clientY:pos.top+x,button:0}))}
 $('palette').children[18].click()
 for(const k of [9,7,23,24,8]){clickTool(k);drag()}
 $('solidBtn').click();drag()
 $('undo').click();$('redo').click()
 clickTool(25);drag();drag()
 clickTool(10);drag()
 const original=c.toDataURL()
 $('submitArt').click()
 const ink=calls.pop()
 check(ink[0].length===6,'draw')
 check(ink[6][6]===18&&ink[6][7]===1&&ink[7][0]===25&&ink[8][0]===10,'tools')
 stage('pending',{step:1,total:16,count:1});fits()
 check(!$('board')&&!$('guessForm')&&$('work').textContent.includes('等待上一位'),'waiting')
 stage('guess',{total:16,count:2,prompt:ink,step:1,category:'动物',subcategory:'哺乳动物',wordLength:3});fits()
 check($('guessBoard').toDataURL()===original,'identical drawing')
 check($('guessHint').textContent==='动物 · 哺乳动物 · 3 个字','initial hint')
 $('guess').value='鹿'
 stage('guess',{left:25})
 check($('guessHint').textContent==='动物 · 哺乳动物 · 3 个字'&&$('guess').value==='鹿','hint on poll')
 $('guessForm').requestSubmit()
 check(calls.pop()==='鹿','guess')
 const chain=[{value:'长颈鹿'},{by:0,value:ink},{by:1,value:'鹿'},{by:2,value:ink},{by:3,value:'梅花鹿'}]
 for(let visible=1;visible<=5;visible++){
  stage('review',{chain,visible,left:15+3*(5-visible)});fits()
  check(visible<5?$('time').textContent==='回放中':$('time').textContent.includes('15 秒'),'review timer')
 }
 const verdict=document.querySelector('.vote')
 check(verdict.querySelectorAll('button').length===2&&verdict.textContent.includes('原题「长颈鹿」 → 最终结果「梅花鹿」'),'one verdict')
 verdict.querySelectorAll('button')[1].click();check(calls.pop()===-1,'vote')
 stage('review',{stamp:'empty',chain:[...chain.slice(0,-1),{by:3,value:null}],visible:5})
 const empty=document.querySelector('.vote')
 check(empty.textContent.includes('最终结果「无」')&&empty.querySelectorAll('button').length===2,'empty verdict')
 empty.querySelector('button').click();check(calls.pop()===1,'empty vote')
 const galleryData={works:[1,3].map(i=>({...chain[i],key:'0-'+i,title:chain[i-1].value})),result:[4,0],original:'长颈鹿',left:15}
 stage('best',galleryData);fits();check($('time').textContent.includes('15 秒'),'like timer')
 $('artList').children[1].click()
 $('previewArt').querySelector('.gold').click()
 check(calls.pop()==='0-3','best vote')
 stage('done',{works:[{...galleryData.works[1],likes:3}]})
 fits();check($('piece0-3')&&$('artList').children.length===1&&!$('work').querySelector('details'),'winner')
 parent.postMessage({width:innerWidth,success:'relay-ok'},'*')
 }catch(e){parent.postMessage({failure:e.message},'*')}
},100)
"""
with tempfile.TemporaryDirectory() as folder:
 path=Path(folder)/'relay.html'
 path.write_text(page.replace('<script>','<script>'+fixture).replace('</script>',test+'</script>'),encoding='utf8')
 for width in [375,1280]:
  wrapper=path.with_name('test.html')
  wrapper.write_text(f'<body><script>onmessage=e=>Object.assign(document.body.dataset,e.data)</script><iframe width="{width}" height="840" src="relay.html"></iframe></body>',encoding='utf8')
  cmd=[sys.argv[1],'--headless','--disable-background-networking','--disable-extensions','--no-first-run',
       '--user-data-dir='+str(Path(folder)/'profile'),'--window-size=1440,960','--virtual-time-budget=700','--dump-dom',wrapper.as_uri()]
  result=subprocess.run(cmd,stdout=subprocess.PIPE,stderr=subprocess.PIPE,timeout=25,check=True)
  body=result.stdout.decode('utf8',errors='replace').partition('<body')[2].split('>')[0]
  print(width,body)
  assert 'data-success="relay-ok"' in body and 'data-failure' not in body and f'data-width="{width}"' in body
