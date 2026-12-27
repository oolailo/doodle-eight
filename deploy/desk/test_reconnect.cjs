const assert=require('node:assert/strict')
const vm=require('node:vm')
const fs=require('node:fs')
const code=JSON.parse(fs.readFileSync(__dirname+'/../release.json','utf8')).html
const script=code.slice(code.indexOf('let failures=0,'),code.indexOf('const phrases='))
let clock=10000,tick,reply,requests=[],events={},renders=[],banner={},message={}
const context=vm.createContext({
 document:{body:{appendChild(){}},createElement:()=>Object.assign(banner,{setAttribute(){},style:{}}),addEventListener:(k,f)=>events[k]=f},
 window:{addEventListener:(k,f)=>events[k]=f},
 AbortController,Date:{now:()=>clock},setTimeout:()=>1,clearTimeout(){},setInterval:f=>tick=f,
 session:null,sessionStorage:{},location:{},state:null,busy:false,queue:[],A:{},rev:5,offset:32,
 active:true,points:[1],selection:null,sock:null,recap:null,$:()=>message,
 home(){context.session=null;context.queue=[];context.resetConnection()},
 render:s=>renders.push(s),renderWatch:s=>renders.push(s),voiceView(){},bulletView(){},
 fetch:async(url,opts)=>{
  requests.push(JSON.parse(opts.body))
  if(!reply)throw Error('offline')
  return {ok:true,json:async()=>reply}
 }
})
vm.runInContext(script,context)
const settle=()=>new Promise(resolve=>setImmediate(resolve))
async function test(){
 const room={code:'123456',key:'seat',players:[],phase:'play'}
 context.session=room
 context.queue.push({a:'ink'},{a:'guess'})
 await context.pump()
 assert.equal(context.queue.length,0)
 assert.equal(context.A.inert,true)
 for(const delay of [1,2,4,8,8]){
  const count=requests.length
  clock+=delay*1000-1;tick();assert.equal(requests.length,count)
  clock++;tick();await settle()
  assert.equal(requests.length,count+1)
  assert.equal(requests.at(-1).a,'poll')
  assert.equal(requests.at(-1).rev,-1)
  assert.equal(requests.at(-1).offset,0)
 }
 reply={...room,lines:[[1,2,3]],rev:6}
 events.online();await settle()
 assert.equal(renders.at(-1),reply)
 assert.equal(context.A.inert,false)
 assert.equal(requests.at(-1).key,'seat')
 reply=null;await context.pump()
 reply={...room,watching:true};events.online();await settle()
 assert.equal(renders.at(-1).watching,true)
 reply={error:'你已被房主移出，座位已失效'}
 await context.pump()
 assert.equal(context.session,null)
 const count=requests.length
 events.online();clock+=20000;tick();assert.equal(requests.length,count)
 context.session=room;reply=null
 context.send('leave');await settle()
 assert.equal(context.session,null)
 console.log('PASS reconnect')
}
test().catch(e=>{console.error(e);process.exitCode=1})
