const vm=require('node:vm'),assert=require('node:assert/strict')
const html=JSON.parse(require('node:fs').readFileSync(__dirname+'/../release.json','utf8')).html
const listeners={},on=(key,fn)=>listeners[key]=fn,frames=[]
const classes=new Set()
const classList={add:k=>classes.add(k),remove:k=>classes.delete(k),toggle:(k,v)=>v?classes.add(k):classes.delete(k)}
const style={setProperty(){},removeProperty(){}}
const match={classList,style,querySelector:()=>({}),contains:()=>true}
const input={id:'answer',closest:()=>match}
const viewport={width:390,height:820,addEventListener:on}
const doc={activeElement:input,addEventListener:on,documentElement:{classList}}
let check
const env={document:doc,window:{visualViewport:viewport,addEventListener:on},A:{style},innerHeight:820,innerWidth:390,
 matchMedia:()=>({matches:true}),MutationObserver:class{observe(){}},setInterval:f=>check=f,clearInterval(){},
 requestAnimationFrame:f=>frames.push(f)}
vm.runInNewContext(html.slice(html.indexOf('// Keep the canvas'),html.indexOf('function say(i)')),env)
listeners.focusin({target:input})
const flush=()=>frames.splice(0).forEach(f=>f())
for(const [width,full,short] of [[390,820,350],[800,380,168]]){
 env.innerHeight=full;env.innerWidth=viewport.width=width
 viewport.height=short;listeners.resize();flush()
 assert(classes.has('answerMode')&&classes.has('answerLocked'))
 viewport.height=full;check();flush()
 assert(!classes.has('answerMode')&&!classes.has('answerLocked'))
 assert.equal(doc.activeElement,input)
}
const elements={},drawn=[]
const ui={clearTimeout(){},setTimeout(){},esc:x=>x,ctx:null,paint:v=>drawn.push(v),
 $:k=>elements[k]??={addEventListener(){},getContext(){}}}
vm.runInNewContext(html.slice(html.indexOf('let recap=null'),html.indexOf('function playerPanel()'))+
 ';recap={best:{likes:2,works:[1,2,3,4,5].map(name=>({name,word:name}))}};artLines=[[1],[2],[3],[4],[5]];awardPage=1;for(let i=0;i<5;i++)stepAward(1)',ui)
assert.deepEqual(drawn,[1,2,3,4,5])
assert(elements.awardCount.textContent.endsWith('7 / 7'))
console.log('PASS keyboard dismissal and tied awards')
