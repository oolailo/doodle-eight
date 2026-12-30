"""Isolated admin navigation test. Uses local fixtures, no live credentials."""
import subprocess,sys,tempfile
from pathlib import Path
page=Path(__file__).with_name('admin.html').read_text(encoding='utf8')
test="""
window.onerror=e=>document.body.dataset.error=e
const fake={c:'成语',active:42,paused:0,levels:[12,18,12],pending:1,disabled:['relay']}
const record={name:'UserA',nickname:'测试',match_id:'abcd1234',games:1,score:3,hits:1,likes:1,rounds:1,draw_hits:0,art:2,guesses:2,correct:1,best:1,yes_votes:3,no_votes:1,art_votes:4}
let calls=[]
window.fetch=async(url,req)=>{
 const d=JSON.parse(req.body);calls.push(d)
 if(d.op==='who_admin')return {json:async()=>({rev:1,total:1,groups:[{id:1,title:'模拟分类',active:8,enabled:1,total:8}],rows:[{id:1,gid:1,title:'模拟分类',name:'测试图牌',image:'⭐',enabled:1}]})}
 return {json:async()=>({cats:['成语'],rows:d.op==='categories'?[fake]:d.tab==='words'?[]:[record],total:1,summary:[1,1,2,2,1,3,1,4,1]})}
}
const wait=()=>new Promise(resolve=>setTimeout(resolve,5))
function check(b,msg){if(!b)throw Error(msg)}
async function run(){
 await login()
 await wait()
 switchTab('categories');await wait()
 check($('rows').textContent.includes('成语'),'category table')
 $('rows').querySelector('[data-a=toggle_relay]').click()
 $('commit').click()
 await wait()
 check(calls.some(d=>d.op==='category_state'&&d.enabled&&d.game==='relay'),'toggle relay')
 $('rows').querySelector('[data-a=catWords]').click();await wait()
 check(tab==='words'&&calls.at(-1).c==='成语','drill down')
 for(const scope of ['draw','relay']){
  $('scope').value=scope;$('scope').onchange();await wait()
  check(tab===scope+'_stats'&&$('rows').textContent.includes(scope==='draw'?'得分':'最佳画作'),'scope '+scope)
  $('rows').querySelector('[data-a=history]').click();await wait()
  check(tab===scope+'_matches'&&calls.at(-1).q==='UserA','history')
 }
 switchTab('who_cards');await wait()
 check($('rows').textContent.includes('测试图牌')&&!$('cardBatch').hidden,'who cards')
 $('rows').querySelector('[data-a=who_edit]').click()
 check($('content').querySelector('[name=name]').value==='测试图牌','edit card')
 $('cancel').click()
 switchTab('who_categories');await wait()
 check($('rows').textContent.includes('模拟分类')&&$('cardBatch').hidden,'who groups')
 document.body.dataset.success='ok'
}
run().catch(e=>document.body.dataset.error=e.message)
"""
with tempfile.TemporaryDirectory() as folder:
 path=Path(folder)/'admin.html'
 path.write_text(page.replace('\nlogin()\n',test),encoding='utf8')
 cmd=[sys.argv[1],'--headless','--disable-background-networking','--disable-extensions','--no-first-run',
      '--user-data-dir='+str(Path(folder)/'profile'),'--virtual-time-budget=1200','--dump-dom',path.as_uri()]
 result=subprocess.run(cmd,stdout=subprocess.PIPE,stderr=subprocess.PIPE,timeout=25,check=True)
 body=result.stdout.decode('utf8',errors='replace').partition('<body')[2].split('>')[0]
 print(body)
 assert 'data-success="ok"' in body and 'data-error' not in body
