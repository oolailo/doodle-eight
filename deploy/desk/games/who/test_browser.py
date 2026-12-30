"""Local headless browser smoke test with simulated game responses. Pass a Chromium executable."""
from pathlib import Path
import json, sys, tempfile, subprocess, ast
base=Path(__file__).resolve().parents[2]
server=json.loads((base.parent/'release.json').read_text(encoding='utf8'))['game']
page=ast.literal_eval(next(x for x in server.splitlines() if x.startswith('WHO_PAGE='))[9:-9])
fixture="""
window.fetch=async(_,opt)=>{
 const body=JSON.parse(opt.body)
 const data=body.action==='status'?{name:'player',nickname:'画家',rooms:[]}:
  body.action==='friends'?{count:0}:{rooms:[],public:[]}
 return {json:async()=>data}
}
window.onerror=msg=>parent.postMessage({failure:String(msg)},'*')
"""
test="""
setTimeout(()=>{
 try{
 function check(x,msg){if(!x)throw Error(msg)}
 function fits(){check(document.documentElement.scrollWidth<=innerWidth+1,'overflow '+innerWidth+' '+document.documentElement.scrollWidth)}
 check(profile?.nickname==='画家'&&!$('playerLobby').hidden,'login')
 fits()
 if(!decks.every(d=>d.length>=10&&new Set(d.map(x=>x[1])).size===d.length))throw Error('cards')
 const base={code:'123456',title:'测试的房间',me:'p0',host:true,decks:['动物','美食','日用品','家居百宝','动漫冒险','数字','交通工具','运动','经典人物','天空太空','游乐设施'],deck:0,
 players:Array.from({length:8},(_,i)=>({nick:'玩家'+i,id:'p'+i,seat:i,online:true,ready:true,score:0,card:i||null}))}
 display({...base,phase:'wait'});fits()
 check(decks.map(d=>d.length).join()==='32,32,32,32,44,10,32,32,64,116,75','sizes')
 for(const deck of [3,4,5,6,7,8,9,10]){
  const count=Math.min(32,decks[deck].length)
  const layout=Array.from({length:count},(_,k)=>decks[deck].length-count+k)
  display({...base,deck,layout,phase:'play',turn:'p0',round:1,flips:[],left:60});fits()
  check(document.querySelectorAll('[data-card]').length===count,'layout')
  if(deck===8)check(document.querySelectorAll('.classic .art').length===32&&document.querySelector('.classic').textContent.includes('爱丽丝'),'classic')
  if(deck===4)check(document.querySelectorAll('.cards .pixelFace').length===12,'sprites')
  if(deck===5){
   check(document.querySelectorAll('.cards text')[9].textContent==='10','ten')
   const old=act
   let call
   act=(a,d)=>call=[a,d.value]
   document.querySelector('[data-card="9"]').click()
   check(call.join()==='flip,9','flip ten')
   document.querySelector('[data-act=choose]').click()
   document.querySelector('[data-card="9"]').click()
   check(call.join()==='guess,9','guess ten')
   act=old;choosing=false
  }
 }
 const live={...base,decks:[...base.decks,'职业'],covers:{职业:'💼'},sizes:{职业:180},deck:11}
 display({...live,players:live.players.map(p=>({...p,card:null})),phase:'wait'});fits()
 const layout=Array.from({length:32},(_,i)=>i+40)
 const extra=Object.fromEntries(layout.map(i=>[i,['模拟职业'+i,'💼']]))
 display({...live,layout,extra,phase:'play',stamp:'db',turn:'p0',round:1,left:60,flips:[]});fits()
 check(document.querySelector('[data-card]').textContent.includes('模拟职业40'),'live')
 display({...base,phase:'play',stamp:'a',turn:'p0',round:1,left:60,flips:[1]});fits()
 check(document.querySelectorAll('[data-card]').length===32,'cards')
 check(document.querySelectorAll('.back').length===1,'back')
 document.querySelector('[data-act=choose]').click()
 check(choosing,'choose')
 let sent;act=(a,d)=>sent=[a,d]
 document.querySelector('[data-card]').click()
 check(sent[0]==='guess'&&sent[1].value===0,'guess')
 display({...base,phase:'done'});fits()
 parent.postMessage({width:innerWidth,success:'who-ok'},'*')
 }catch(e){parent.postMessage({failure:e.message},'*')}
},100)
"""
with tempfile.TemporaryDirectory() as folder:
 path=Path(folder)/'who.html'
 path.write_text(page.replace('<script>','<script>'+fixture).replace('</script>',test+'</script>'),encoding='utf8')
 for width in [360,390,1280]:
  wrapper=path.with_name('test.html')
  wrapper.write_text(f'<body><script>onmessage=e=>Object.assign(document.body.dataset,e.data)</script><iframe width="{width}" height="840" src="who.html"></iframe></body>',encoding='utf8')
  cmd=[sys.argv[1],'--headless','--disable-background-networking','--disable-extensions','--no-first-run',
       '--user-data-dir='+str(Path(folder)/'profile'),'--window-size=1440,960','--virtual-time-budget=700','--dump-dom',wrapper.as_uri()]
  result=subprocess.run(cmd,stdout=subprocess.PIPE,stderr=subprocess.PIPE,timeout=25,check=True)
  body=result.stdout.decode('utf8',errors='replace').partition('<body')[2].split('>')[0]
  print(width,body)
  assert 'data-success="who-ok"' in body and 'data-failure' not in body and f'data-width="{width}"' in body
