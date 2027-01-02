const assert=require('node:assert/strict'),vm=require('node:vm'),fs=require('node:fs')
const js=fs.readFileSync(0,'utf8').split('<script>')[1].split('</script>')[0]
const nodes={pencil:{content:{cloneNode:()=>node()}}},calls=[],timers=[],storage=new Map()
nodes.bluffArt=nodes.texasArt=nodes.diceArt=nodes.whoArt=nodes.relayArt={content:{cloneNode:()=>node()}}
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
 const settings=nodes.accountSettings
 settings.showModal=()=>settings.open=true
 settings.close=()=>settings.open=false
 nodes.accountGear.onclick()
 assert.equal(settings.open,true)
 assert.equal(nodes.accountInfo.textContent,'小鹿 · 账号 account')
 const menu=nodes.playerPanel.innerHTML.split('<dialog id="accountSettings"')[1].split('</dialog>')[0]
 for(const id of ['renamePlayer','changePassword','signOut']){
  assert(menu.includes('id="'+id+'"'))
  assert.equal(typeof nodes[id].onclick,'function')
 }
 assert(!menu.includes('myStats'))
 nodes.closeAccount.onclick()
 assert.equal(settings.open,false)
 assert.equal(nodes.games.children[0].href,'/?game=draw')
 assert.equal(nodes.games.children[1].href,'/?game=relay')
 assert.equal(nodes.games.children[2].href,'/?game=who')
 assert.equal(nodes.games.children[3].href,'/?game=dice')
 assert.equal(nodes.games.children[4].href,'/?game=texas')
 assert.equal(nodes.games.children[5].href,'/?game=bluff')
 assert.match(nodes.friendButton.textContent,/2 条消息/)
 assert.deepEqual(timers.map(x=>x.ms),[12000])
 document.hidden=true
 await timers[0].fn()
 assert.equal(calls.length,2)
 context.friendContext().enterRoom('watch',{code:'123456',game:'draw'})
 assert.equal(location.url,'/?game=draw')
 assert.equal(JSON.parse(storage.get('party.follow')).action,'watch')
 const sent=[]
 const lobby={$:document.getElementById,session:null,busy:false,sessionStorage:{getItem:k=>storage.get(k),removeItem:k=>storage.delete(k)},
  send:(action,data)=>sent.push([action,data.code])}
 vm.runInNewContext(fs.readFileSync(__dirname+'/games/draw/lobby.js','utf8'),lobby)
 lobby.openLobby=()=>{}
 lobby.drawLobby({rooms:[]})
 assert.equal(nodes.joinCode.open,false)
 assert.match(lobby.lobbyMarkup(),/<summary>房号加入<\/summary>/)
 nodes.room.value='123456'
 lobby.drawLobby({rooms:[]})
 assert.equal(nodes.joinCode.open,true)
 assert.deepEqual(sent,[['watch','123456']])
 console.log('PASS party home and friend navigation')
})
