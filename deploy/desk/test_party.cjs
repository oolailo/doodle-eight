const assert=require('node:assert/strict'),vm=require('node:vm'),fs=require('node:fs')
const js=fs.readFileSync(0,'utf8').split('<script>')[1].split('</script>')[0]
const nodes={pencil:{content:{cloneNode:()=>node()}}},calls=[],timers=[],storage=new Map()
function node(){
 const fields={}
 return {isConnected:true,children:[],append(el){this.children.push(el)},
  replaceChildren(){this.children=[]},querySelector(q){return fields[q]??=node()}}
}
const document={getElementById:id=>nodes[id]??=node(),createElement:node,querySelector:()=>null,addEventListener(){}}
const location={hash:'',assign(url){this.url=url},replace(url){this.url=url}}
const context={document,location,window:{addEventListener(){}},AbortSignal,
 sessionStorage:{setItem:(k,v)=>storage.set(k,v)},
 setInterval(fn,ms){timers.push({fn,ms})},clearInterval(){},
 async fetch(url,options){
  assert.equal(url,'/game')
  const body=JSON.parse(options.body)
  calls.push(body)
  return {json:async()=>body.action==='status'?{name:'account',nickname:'小鹿',rooms:[]}:{count:2}}
 }}
vm.runInNewContext(js,{location:{hash:'#123456',replace(url){assert.equal(url,'/?game=draw#123456')}}})
vm.runInNewContext(js,context)
setImmediate(async()=>{
 assert.deepEqual(calls.map(x=>x.action),['status','friends'])
 assert.equal(calls[1].badgeOnly,true)
 assert.equal(nodes.playerLobby.hidden,false)
 assert.equal(nodes.games.children[0].href,'/?game=draw')
 assert.match(nodes.friendButton.textContent,/2 条消息/)
 assert.deepEqual(timers.map(x=>x.ms),[12000])
 document.hidden=true
 await timers[0].fn()
 assert.equal(calls.length,2)
 context.friendContext().enterRoom('watch',{code:'123456',game:'draw'})
 assert.equal(location.url,'/?game=draw')
 assert.equal(JSON.parse(storage.get('party.follow')).action,'watch')
 const sent=[]
 const lobby={session:null,busy:false,sessionStorage:{getItem:k=>storage.get(k),removeItem:k=>storage.delete(k)},
  send:(action,data)=>sent.push([action,data.code])}
 vm.runInNewContext(fs.readFileSync(__dirname+'/lobby.js','utf8'),lobby)
 lobby.openLobby=()=>{}
 lobby.drawLobby({rooms:[]})
 lobby.drawLobby({rooms:[]})
 assert.deepEqual(sent,[['watch','123456']])
 console.log('PASS party home and friend navigation')
})
