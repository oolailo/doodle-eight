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
 const base={code:'123456',title:'画家的接龙',players:['甲','乙','丙','丁'].map(nick=>({nick,online:true,ready:true})),
   host:true,hostIndex:0,me:0,steps:4,count:0,left:90,step:0,index:0}
 const stage=(phase,data)=>display({...base,phase,stamp:phase,...data})
 stage('wait',{});check(!$('start').disabled,'start');fits()
 stage('draw',{prompt:'长颈鹿'});fits()
 const c=$('board')
 c.setPointerCapture=()=>{}
 const pos=c.getBoundingClientRect()
 for(const [type,x] of [['pointerdown',15],['pointermove',70],['pointerup',70]])
  c.dispatchEvent(new PointerEvent(type,{pointerId:1,clientX:pos.left+x,clientY:pos.top+x,button:0}))
 const calls=[]
 act=(a,d)=>calls.push(d.value)
 $('submitArt').click()
 const ink=calls.pop()
 check(ink[0].length===6,'draw')
 stage('guess',{prompt:ink,step:1});fits()
 $('guess').value='鹿';$('guessForm').requestSubmit()
 check(calls.pop()==='鹿','guess')
 const chain=[{value:'长颈鹿'},{by:0,value:ink},{by:1,value:'鹿'},{by:2,value:ink},{by:3,value:'梅花鹿'}]
 for(let visible=1;visible<=5;visible++){stage('review',{chain,visible});fits()}
 check($('cast').disabled,'require verdict')
 for(const b of document.querySelectorAll('.vote button:first-child'))b.click()
 $('cast').click();check(calls.pop().join()==='1,1','votes')
 const galleryData={chains:[chain],results:[[[4,0],[2,2]]]}
 stage('best',galleryData);fits()
 $('artList').children[1].click()
 $('previewArt').querySelector('.gold').click()
 check(calls.pop()==='0-3','best vote')
 stage('done',{...galleryData,winners:['0-3'],votes:{'0-3':3}})
 fits();check($('piece0-3'),'winner')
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
