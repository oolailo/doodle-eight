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
 const base={code:'123456',title:'测试房间',me:'p0',host:true,decks:['测试甲','测试乙'],deck:0,sizes:{测试甲:200,测试乙:10},
 players:Array.from({length:8},(_,i)=>({nick:'玩家'+i,id:'p'+i,seat:i,online:true,ready:true,score:0,card:i||null}))}
 display({...base,players:base.players.map(p=>({...p,card:null})),phase:'wait'});fits()
 check(document.querySelectorAll('.spot').length===8,'seats')
 openPacks();fits()
 $('allPacks').click()
 check(document.querySelectorAll('#packList .gold').length===2,'all')
 $('allPacks').click()
 check($('savePacks').disabled,'empty')
 $('packList').lastChild.click()
 check(!$('savePacks').disabled,'single')
 $('packDialog').close()
 const board=Array.from({length:32},(_,i)=>['模拟图牌'+i,'🍏'])
 display({...base,phase:'play',deal:'short',board:board.slice(0,10),deck:1,turn:'p0',round:1,left:60,flips:[]});fits()
 check(document.querySelectorAll('[data-card]').length===10,'short')
 display({...base,phase:'play',deal:'full',board,stamp:'a',turn:'p0',round:1,left:60,flips:[]})
 display({...base,phase:'play',deal:'full',stamp:'a',turn:'p0',round:1,left:59,flips:[1]});fits()
 check(document.querySelectorAll('[data-card]').length===32,'cards')
 check(document.querySelectorAll('.back').length===1,'back')
 document.querySelector('[data-act=choose]').click()
 check(choosing,'choose')
 let sent;act=(a,d)=>sent=[a,d]
 document.querySelector('[data-card]').click()
 check(sent[0]==='guess'&&sent[1].value===0,'guess')
 display({...base,phase:'done',deal:'full'});fits()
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
