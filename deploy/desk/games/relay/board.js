/* PALETTE */
function board(id){return '<canvas width="800" height="480" id="'+id+'"></canvas>'}
function renderer(ctx){
function bucket(x,y,color){
 const im=ctx.getImageData(0,0,800,480),px=im.data
 const start=Math.min(479,y)*800+Math.min(799,x)
 function read(i,k){return 255-Math.round((255-px[i*4+k])*px[i*4+3]/255)}
 const r=read(start,0),g=read(start,1),b=read(start,2)
 const rgb=parseInt(palette[color].slice(1),16),R=rgb>>16,G=rgb>>8&255,B=rgb&255
 if(r===R&&g===G&&b===B)return
 const seen=new Uint8Array(384000),stack=new Int32Array(384000)
 let n=0
 function push(i){
  if(seen[i])return
  seen[i]=1
  if(Math.abs(read(i,0)-r)<=24&&Math.abs(read(i,1)-g)<=24&&Math.abs(read(i,2)-b)<=24)stack[n++]=i
 }
 push(start)
 while(n){
  const i=stack[--n],j=i*4
  px[j]=R;px[j+1]=G;px[j+2]=B;px[j+3]=255
  if(i%800)push(i-1)
  if(i%800!==799)push(i+1)
  if(i>=800)push(i-800)
  if(i<383200)push(i+800)
 }
 ctx.putImageData(im,0,0)
}
function paste(sx,sy,w,h,dx,dy){
 ctx.drawImage(ctx.canvas,sx,sy,w,h,dx,dy,w,h)
}
/* PAINT */
return paint
}
function draw(canvas,lines){
 const ctx=canvas.getContext('2d'),paint=renderer(ctx)
 ctx.clearRect(0,0,800,480)
 for(const line of lines||[])paint(line)
}
function drawing(){
 const canvas=$('board'),ctx=canvas.getContext('2d'),paint=renderer(ctx),lines=[],redo=[]
 const back=canvas.cloneNode(),snapshot=back.getContext('2d')
 let pointer=null,color=0,width=10,tool=0,solid=false,selection=null,draft=null
 function point(e){
  const r=canvas.getBoundingClientRect()
  return [Math.max(0,Math.min(800,Math.round((e.clientX-r.left)*800/r.width))),
          Math.max(0,Math.min(480,Math.round((e.clientY-r.top)*480/r.height)))]
 }

 function highlight(){
  for(const b of $('brush').querySelectorAll('[data-tool]'))b.setAttribute('aria-pressed',+b.dataset.tool===tool)
  for(const b of $('palette').children)b.setAttribute('aria-pressed',+b.dataset.color===color)
  $('solidBtn').disabled=![7,8,23,24].includes(tool)
  $('solidBtn').textContent=solid?'实心':'空心'
  $('solidBtn').setAttribute('aria-pressed',solid)
  $('hint').textContent=tool===25?(selection?'点击画布粘贴，再点复制取消':'拖动框选要复制的区域'):
   tool===7?'从圆心向外拖动':tool===10?'点击封闭区域填色':''
 }
 $('widthSel').oninput=e=>{$('widthOut').value=width=+e.target.value}
 $('brush').onclick=e=>{
  const b=e.target.closest('button')
  if(!b||pointer!==null)return
  if(selection){selection=null;draw(canvas,lines)}
  if(b.dataset.tool!=null)tool=+b.dataset.tool
  if(b.dataset.color!=null){
   color=+b.dataset.color
   if(color===6||tool===25)tool=0
  }
  if(b.id==='solidBtn')solid=!solid
  if(b.id==='undo'&&lines.length)redo.push(lines.pop())
  if(b.id==='redo'&&redo.length)lines.push(redo.pop())
  if(b.id==='clear'&&lines.length&&confirm('清空这幅画？'))lines.length=redo.length=0
  if(['clear','undo','redo'].includes(b.id))draw(canvas,lines)
  highlight()
 }
 highlight()
 function commit(line){
  lines.push(line);redo.length=0;paint(line)
 }
 canvas.onpointerdown=e=>{
  if(pointer!==null||e.button!==0)return
  const [x,y]=point(e),used=lines.reduce((n,l)=>n+l.length,0)
  if(used>5992||lines.length>=300){$('hint').textContent='画板已满，请撤销或提交';return}
  if(tool===10){
   if(lines.filter(l=>l[0]===10).length>=10){$('hint').textContent='每幅画最多填充 10 次';return}
   return commit([10,1,x,y,0,0,color,0])
  }
  if(selection){
   const [sx,sy,w,h]=selection
   ctx.clearRect(0,0,800,480);ctx.drawImage(back,0,0)
   commit([25,sx,sy,w,h,Math.max(0,x-Math.floor(w/2)),Math.max(0,y-Math.floor(h/2))])
   selection=null;highlight();return
  }
  pointer=e.pointerId;canvas.setPointerCapture(pointer)
  snapshot.clearRect(0,0,800,480);snapshot.drawImage(canvas,0,0)
  draft=tool?[tool,width,x,y,x,y,color,+solid]:[color<7?color:color+4,color===6?Math.max(32,width):width,x,y]
  function preview(event){
   if(event.pointerId!==pointer)return
   const [X,Y]=point(event)
   if(tool){draft[4]=X;draft[5]=Y}
   else if(used+draft.length<6000&&Math.hypot(X-draft.at(-2),Y-draft.at(-1))>=3)draft.push(X,Y)
   ctx.clearRect(0,0,800,480);ctx.drawImage(back,0,0)
   if(tool!==25)return paint(draft)
   ctx.save();ctx.strokeStyle='#7546d2';ctx.lineWidth=2;ctx.setLineDash([6,4])
   ctx.strokeRect(x,y,X-x,Y-y);ctx.restore()
  }
  canvas.onpointermove=preview
  canvas.onpointerup=canvas.onpointercancel=canvas.onlostpointercapture=event=>{
   if(event.pointerId!==pointer)return
   if(event.type==='pointerup')preview(event)
   pointer=null;canvas.onpointermove=null
   if(tool===25){
    const X=draft[4],Y=draft[5]
    if(X!==x&&Y!==y)selection=[Math.min(x,X),Math.min(y,Y),Math.abs(X-x),Math.abs(Y-y)]
    else draw(canvas,lines)
    highlight()
   }else{lines.push(draft);redo.length=0}
  }
  preview(e)
 }
 $('submitArt').onclick=()=>{
  if(pointer!==null)return
  if(!lines.some(l=>l[0]!==6&&l[0]!==25)){$('hint').textContent='请先画出内容';return}
  act('submit',{value:lines})
 }
}
function toolbarMarkup(){
 const names=['黑','红','橙','绿','蓝','紫','橡皮擦','白色','灰色','棕色','肤色','粉色','深红','黄色','浅绿','深绿','青色','天蓝','深蓝']
 const tools=[[0,'画笔'],[9,'直线'],[7,'圆形'],[23,'椭圆'],[8,'方框'],[24,'平行四边形'],[10,'填充'],[25,'复制']]
 return '<div id="brush"><div class="shapes">'+tools.map(([k,t])=>'<button data-tool="'+k+'">'+t+'</button>').join('')+
  '<button id="solidBtn"></button></div><div class="palette" id="palette">'+
  palette.map((v,i)=>'<button aria-label="'+names[i]+'" data-color="'+i+'" style="background:'+v+'">'+(i===6?'擦':i===7?'白':'')+'</button>').join('')+
  '</div><div class="tools"><label>粗细<input id="widthSel" type="range" min="1" max="60" value="10"><output id="widthOut">10</output></label>'+
  '<button id="undo">撤销</button><button id="redo">重做</button><button id="clear">清空</button></div><small id="hint"></small></div>'
}
