#!/bin/bash
set -euo pipefail
cd /
umask 022
dir=/opt/doodle12
unit=/etc/systemd/system/doodle12.service
port=${1:-18781}
[[ $EUID == 0 && -d /run/systemd/system ]] || { echo '需要 root 和 systemd'; exit 1; }
if [[ $port == remove ]]; then
 grep -qx '# doodle12-v1' "$unit" || exit 1
 systemctl disable --now doodle12.service
 rm -- "$unit" "$dir/game.py" "$dir/index.html"
 rmdir "$dir" || true
 systemctl daemon-reload
 exit
fi
[[ ! -e $dir && ! -e $unit && ! -L $unit ]] || { echo '已有同名服务或目录，停止安装'; exit 1; }
[[ $port =~ ^[1-9][0-9]{3,4}$ ]] && ((port>=1024 && port<=65535)) || exit 1
if [[ ! -x /usr/bin/python3 ]]; then apt-get update; apt-get install -y python3; fi
/usr/bin/python3 - "$port" <<'CHECK'
import socket,sys
with socket.socket() as s:
 try:s.bind(('',int(sys.argv[1])))
 except OSError:sys.exit('端口不可用，请换端口')
CHECK
mkdir "$dir"
cat >"$dir/game.py" <<'DOODLEFILE'
import json,time,secrets,threading,sys,os,random
from http.server import BaseHTTPRequestHandler,ThreadingHTTPServer
from pathlib import Path
page=Path(__file__).with_name('index.html').read_bytes()
words='长颈鹿 潜水艇 烤红薯 月亮 猫头鹰 火锅 爬山 吹泡泡 冰淇淋 摩天轮 恐龙 袋鼠 降落伞 向日葵 金字塔 过山车 独角兽 打喷嚏 抓娃娃 钓鱼 热气球 螃蟹 西瓜 仙人掌 大熊猫 喝奶茶 烤串 海盗船 洗头发 望远镜 打篮球 龙卷风 太阳镜 圣诞树 刷牙 雪人 孔雀开屏 对牛弹琴 画蛇添足 鸡飞狗跳 井底之蛙 掩耳盗铃 守株待兔 狼吞虎咽 跳绳 打伞 滑雪 机器人 章鱼 飞碟 直升机 披萨 蝴蝶 电风扇 打呼噜 骑自行车 红绿灯 旋转木马 蜘蛛网 水母'.split()
rooms={}
lock=threading.Lock()
def require(ok,msg='操作已过期'):
 if not ok: raise ValueError(msg)
def next_round(r,t):
 for u in r['players'].values():u['solved']=0
 r.update(total=0,turn=r['turn']+1,phase='play',until=t+60,lines=[],rev=r['rev']+1,chat=[],win='',word=r['deck'].pop())
def api(d):
 t=time.monotonic();a=d['a'];code=d.get('code');key=d.get('key')
 if a=='create':
  for c in list(rooms):
   if t-rooms[c]['last']>3600:del rooms[c]
  require(len(rooms)<64,'房间已满')
  code=str(100000+secrets.randbelow(900000))
  while code in rooms:code=str(100000+secrets.randbelow(900000))
  rooms[code]=dict(last=t,players={},phase='wait',turn=-1,rev=0,lines=[],chat=[],win='',word='',until=0)
 require(code in rooms,'房间不存在或已失效')
 r=rooms[code];p=r['players']
 if r['phase'] in ('wait','done'):
  for k in list(p):
   if t-p[k]['seen']>90:del p[k]
 if a in ('create','join'):
  n=d['name'].strip()[:10];require(n,'先填昵称')
  require(r['phase'] in ('wait','done'),'游戏进行中')
  require(len(p)<12,'已经满员')
  require(all(u['name']!=n for u in p.values()),'昵称已被使用')
  key=secrets.token_urlsafe(24);p[key]=dict(name=n,score=0,seen=t)
 require(key in p,'座位已失效')
 me=p[key];me['seen']=r['last']=t
 if r['phase']=='play' and (t>=r['until'] or t-list(p.values())[r['turn']]['seen']>18):
  r.update(phase='show',until=t+5)
 if r['phase']=='show' and t>=r['until']:
  if r['turn']+1==len(p):r['phase']='done'
  else:next_round(r,t)
 host=next(k for k in p if t-p[k]['seen']<15)
 if a=='leave':
  require(r['phase'] in ('wait','done'));del p[key];return {}
 if a=='start':
  require(key==host and r['phase'] in ('wait','done'))
  require(len(p)>=2 and all(t-u['seen']<15 for u in p.values()),'至少两人，且所有座位都在线才能开始')
  for u in p.values():u['score']=0
  r.update(deck=random.sample(words,12),turn=-1,total=0);next_round(r,t)
 i=list(p).index(key);artist=i==r['turn']
 if a in ('ink','undo','clear','guess','pass'):
  require(r['phase']=='play' and d['turn']==r['turn'])
  if a=='guess':
   require(not artist and not me['solved'])
   s=d['text'].strip()[:40];require(s and t-me.get('said',-1)>.45,'请稍后再猜');me['said']=t
   if ''.join(s.split())==r['word']:
    if not r['win']:
     list(p.values())[r['turn']]['score']+=1
     r['until']=min(r['until'],t+30)
    me['solved']=len(p)-sum(bool(u['solved']) for u in p.values())
    me['score']+=me['solved']
    r['win']+=('、' if r['win'] else '')+me['name']
    r['chat']=(r['chat']+[[me['name'],'✅ 猜中了！+'+str(me['solved'])]])[-16:]
    if all(j==r['turn'] or u['solved'] for j,u in enumerate(p.values())):r.update(phase='show',until=t+5)
   else:r['chat']=(r['chat']+[[me['name'],s]])[-16:]
  else:
   require(artist)
   if a=='pass':require(not r['win']);r.update(phase='show',until=t+5)
   elif a=='ink':
    v=d['v'];require(4<=len(v)<=300 and len(v)%2==0 and all(type(x)==int and 0<=x<=1000 for x in v) and v[0]<7 and v[1] in (4,10,20,40))
    require(len(r['lines'])<2500)
    require(r['total']+len(v)<=50000,'本局画笔用量已满')
    if d.get('new') or not r['lines']:r['lines'].append([])
    r['lines'][-1].append(v);r['total']+=len(v)
   else:
    if a=='clear':r['lines']=[];r['total']=0
    elif r['lines']:r['total']-=sum(map(len,r['lines'].pop()))
    r['rev']+=1
 lines=[b for l in r['lines'] for b in l]
 offset=d.get('offset',0) if d.get('rev')==r['rev'] else 0
 return dict(solved=me.get('solved',0),code=code,key=key,me=i,host=key==host,players=[[u['name'],u['score'],t-u['seen']<15] for u in p.values()],phase=r['phase'],turn=r['turn'],left=max(0,int(r['until']-t+.99)),word=r['word'] if artist or r['phase']!='play' else '',length=len(r['word']),win=r['win'],chat=r['chat'],rev=r['rev'],lines=lines[offset:])
class Handler(BaseHTTPRequestHandler):
 protocol_version="HTTP/1.1"
 disable_nagle_algorithm=True
 def setup(self):
  super().setup();self.connection.settimeout(8)
 def log_message(self,*args):pass
 def send(self,b,typ):
  self.send_response(200);self.send_header('Content-Type',typ+'; charset=utf-8');self.send_header('Cache-Control','no-store');self.send_header('Content-Length',str(len(b)));self.end_headers();self.wfile.write(b)
 def do_GET(self):self.send(page,'text/html')
 def do_POST(self):
  if self.path!='/game' or self.headers.get('Content-Type')!='application/json':return self.send_error(400)
  try:
   n=int(self.headers['Content-Length']);require(0<n<=4096)
   d=json.loads(self.rfile.read(n))
   with lock:result=api(d)
  except ValueError as e:result={'error':str(e)[:80]}
  except Exception:result={'error':'请求无效'}
  self.send(json.dumps(result).encode(),'application/json')
if __name__=='__main__':
 ThreadingHTTPServer.request_queue_size=64
 ThreadingHTTPServer((os.getenv('BIND','0.0.0.0'),int(sys.argv[1])),Handler).serve_forever()
DOODLEFILE
cat >"$dir/index.html" <<'DOODLEFILE'
<!doctype html><html lang=zh><meta charset=utf-8><meta name=viewport content="width=device-width,initial-scale=1"><title>你画我猜 · 12 人派对</title>
<style>
*{box-sizing:border-box}body{margin:0;color:#242333;background-color:#fff9e9;background-image:radial-gradient(#decfb5 1px,transparent 1px);background-size:20px 20px;font:16px system-ui,sans-serif;text-align:center}main{max-width:840px;margin:auto;padding:18px}header,.row{display:flex;align-items:center;justify-content:space-between;gap:8px}button,input,select{font:inherit;font-weight:750;color:inherit;border:2px solid #242333;border-radius:14px;background:white;padding:10px;min-width:0}button{cursor:pointer;box-shadow:2px 3px #242333}button:active{transform:translateY(2px);box-shadow:none}header{font-weight:900}header button{font-size:14px;border-radius:30px}article{background:#fffefa;border:3px solid;border-radius:26px;padding:clamp(14px,3vw,30px);box-shadow:5px 6px #242333;margin:18px 0}.grid{display:grid;grid-template-columns:repeat(4,1fr);gap:12px;margin:18px 0}.person{border:2px solid;border-radius:17px;padding:10px 3px;min-width:0;overflow:hidden;font-weight:bold}.person span{display:block;font-size:40px}.person input{background:transparent;border:none;text-align:center;width:100%;padding:5px 0;border-radius:6px}.person input:focus{background:white}.primary{background:#ffcf36;width:100%;font-size:21px;padding:14px;margin-top:18px}p{color:#645e70;font-size:14px}h2{margin:5px 0}svg{width:100%;max-width:560px;display:block;margin:10px auto -8px}canvas{background:white;width:100%;border-radius:14px;border:2px solid;touch-action:none;margin:12px 0}.tools{display:flex;gap:9px;flex-wrap:wrap;justify-content:center;align-items:center}.tools button{padding:6px;box-shadow:none}.dot{width:29px;height:29px;border-radius:50%}.on{outline:3px solid #8263fc;outline-offset:2px}dialog{max-width:min(420px,90vw);border:3px solid;border-radius:20px;color:inherit;line-height:1.9}dialog::backdrop{background:#24233388}strong{color:#7544cc}#secret{letter-spacing:4px;font-size:34px;padding:25px 0;background:#fff1bd;border-radius:16px;margin:20px 0}b{overflow-wrap:anywhere}@media(max-width:540px){main{padding:12px}.grid{gap:7px}.person span{font-size:31px}.person{font-size:14px}select{padding:7px}article{margin:14px 0}.row{font-size:14px}canvas{aspect-ratio:1/1}}
</style>
<style>canvas{aspect-ratio:5/3!important;margin:6px 0}article{margin:10px 0;padding:14px}.person{font-size:14px;overflow-wrap:anywhere}.person span{font-size:28px}#chat{height:88px;overflow:auto;text-align:left;overflow-wrap:anywhere;margin:8px}#msg{color:#bd382c}input{flex:1;width:100%}#roster{font-size:13px;overflow-wrap:anywhere;line-height:2}#board{margin:8px 0}.grid{gap:6px}button{font-size:15px;touch-action:manipulation}button:active{filter:brightness(.85)}input{font-size:16px}</style>
<style>
#pad{display:block;border:0;outline:2px solid #242333;-webkit-touch-callout:none;user-select:none}
@media(max-width:600px) and (orientation:portrait){
main:has(.match){padding:5px}.match{padding:6px;box-shadow:none}.sheet{margin:10px 0}
}
@media(orientation:landscape) and (max-height:600px),(orientation:landscape) and (pointer:coarse){
main:has(.match){max-width:none;padding:0}
main:has(.match)>header,main:has(.match)>#msg{display:none}
.match{display:grid;grid-template-columns:minmax(0,1fr) clamp(175px,25vw,300px);grid-template-rows:1fr;height:100vh;height:100dvh;gap:10px;margin:0;padding:6px;border:0;background:transparent;box-shadow:none}
.match>.row,.match>aside{grid-column:2;grid-row:1;min-width:0}
.match>.row{align-self:start;font-size:13px;height:34px;line-height:16px;overflow-wrap:anywhere}
#time{white-space:nowrap}
.sheet{grid-column:1;grid-row:1;min-height:0;min-width:0;display:grid;place-items:center;container-type:size}
#pad{width:min(100%,166.6667cqh);height:auto;margin:0;border-radius:8px}
.match>aside{margin-top:38px;min-height:0;overflow:auto;overscroll-behavior:contain;background:#fffefa;border-radius:12px;padding:6px}
#control{position:sticky;top:-6px;background:#fffefa;padding:6px 0;z-index:1}
.tools{gap:7px}.tools button,.tools select,form button{font-size:13px;padding:6px 5px;min-height:32px}.tools .dot{width:32px}
#chat{height:auto;max-height:28dvh;margin:5px;font-size:14px}#chat:empty{display:none}
#roster{font-size:12px;line-height:1.7;border-top:1px dashed #ccc;padding-top:5px}
#answer{padding:7px 4px}.match h2{font-size:18px}
}
</style><main><header>🎨 涂鸦派对 <button onclick="rules.showModal()">玩法说明</button></header><div id=msg></div><section id=app></section></main>
<dialog id=rules>分享房号给朋友，2～12 人轮流作画。每人 60 秒，不能写字或拼音。首位猜中得本局总人数对应的分数，之后每名递减 1 分，画手每轮最多得 1 分。首位猜中后最多再猜 30 秒，全部猜中提前结束。每人画一次，最高分获胜。掉线后可在原标签页刷新重连。<br><button onclick="rules.close()">明白了</button></dialog>
<script>
const $=s=>document.getElementById(s),A=$('app'),esc=s=>String(s).replaceAll('&','&amp;').replaceAll('<','&lt;').replaceAll('>','&gt;'),icons=[...'🐱🐶🐸🐰🐼🐥🐻🐨🦊🐯🐵🐧'],palette=['#242333','#f54848','#ffad12','#23ad74','#3683ef','#9955de','#ffffff']
let session=JSON.parse(sessionStorage.party||'null'),state,view='',busy=false,queue=[],rev=-1,offset=0,ctx,ink=0,active=null,points=[],fresh=false
function home(){
view='';state=null;session=null;sessionStorage.removeItem('party');queue=[];rev=-1;offset=0
A.innerHTML=`<svg viewBox="0 0 550 158" stroke="#242333" stroke-width="4" stroke-linejoin="round" stroke-linecap="round">
<path fill="#ffcf36" d="M52 29l6 17 17 5-17 6-6 18-6-18-16-6 16-5Z"/><path stroke="#fa7557" d="M100 105q62 30 157 10t176 1" fill="none" stroke-width="9"/>
${[...'你画我猜'].map((x,i)=>'<text font-family="sans-serif" font-weight="1000" font-size="82" fill="'+['#ffcd37','#ff866b','#8cd9ff','#b99afa'][i]+'" transform="translate('+(100+i*86)+' '+(i%2?99:106)+') rotate('+(i%2?5:-6)+')">'+x+'</text>').join('')}
<g transform="rotate(32 490 80)"><rect x="472" y="22" width="35" height="90" rx="8" fill="#ffcf36"/><path fill="#ffa1ac" d="M472 45V30q0-8 8-8h19q8 0 8 8v15Z"/><path fill="#ffe2bb" d="M472 111l18 32 17-32Z"/><path d="M485 133h10l-5 10Z"/><path fill="none" d="M482 69v4m15-4v4m-12 9q5 6 10 0"/></g><path stroke="#8263fc" fill="none" d="M25 105q20-25 28 0t28-3"/></svg>
<article><h2>12 人联机局</h2><p>按答对顺序计分 · 横屏画布更大</p><input id=nick maxlength=10 placeholder="你的昵称"><button class=primary onclick="send('create',{name:nick.value})">创建房间</button><p>或者加入好友的房间</p><div class=row><input id=room inputmode=numeric maxlength=6 placeholder="六位房号"><button onclick="send('join',{name:nick.value,code:room.value.trim()})">加入</button></div></article>`
room.value=location.hash.slice(1).match(/^\d{6}$/)?.[0]||''}
function send(a,data={}){queue.push({a,turn:state?.turn,...data});pump()}
async function pump(){
 if(busy||(!session&&!queue.length))return
 busy=true;let q=queue.shift()||{a:'poll'},controller=new AbortController(),timeout=setTimeout(()=>controller.abort(),6000)
 try{
 let s=await (await fetch('/game',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({...session,...q,rev,offset}),signal:controller.signal})).json()
 if(s.error){if(s.error.includes('失效'))home();$('msg').textContent=s.error;return}
 if(q.a=='leave'){location.hash='';home();return}
 if(q.a!='poll'||$('msg').textContent.includes('网络'))$('msg').textContent=''
 session={code:s.code,key:s.key};sessionStorage.party=JSON.stringify(session);state=s;render(s)
 }catch(e){$('msg').textContent='网络中断，请检查连接'+(session?'，正在重连…':'');rev=-1}
 finally{clearTimeout(timeout);last=Date.now();busy=false;if(queue.length)pump()}
}
if(!session)home();else pump();setInterval(()=>{if(!busy&&session&&Date.now()-last>(state?.phase==="play"?160:800))pump()},80);var last=0;
function render(s){
 let p=s.players,artist=s.turn===s.me,k=s.phase+s.turn,changed=k!==view
 if(changed){view=k;active=null;points=[];rev=-1;offset=0}
 if(['wait','done'].includes(s.phase)){
 let sig=JSON.stringify([p,s.host]);if(!changed&&A.dataset.sig===sig)return;A.dataset.sig=sig;let done=s.phase=='done',max=Math.max(...p.map(x=>x[1]))
 A.innerHTML=`<article><h2>房间 ${s.code} · ${p.length}/12</h2><p>${done?'🏆 '+p.filter(x=>x[1]===max).map(x=>esc(x[0])).join('、')+' 获胜':'将下方网址发给好友，输入昵称后加入'}</p><input readonly onclick="this.select()" value="${location.origin}${location.pathname}?v=vps12#${s.code}"><div class=grid>${icons.map((x,i)=>'<div class=person style="background:'+(i===s.me?'#ffdf78':'#f1ecff')+'"><span>'+x+'</span>'+(p[i]?esc(p[i][0])+(p[i][2]?'':' · 离线')+(done?'<br>'+p[i][1]+' 分':''):'空位')+'</div>').join('')}</div><button onclick="send('leave')">离开房间</button>${s.host?'<button class=primary onclick="send(\'start\')">'+(done?'再来一局':'开始游戏')+'</button>':'<p>等待房主开始</p>'}</article>`
 return}
 if(changed){
 A.innerHTML=`<article class=match><div class=row><b id=label></b><strong id=time></strong></div><div class=sheet><canvas width=1000 height=600 id=pad></canvas></div><aside><div id=control></div><div id=chat></div><div id=roster></div></aside></article>`
 ctx=pad.getContext('2d')
 if(s.phase=='show')control.innerHTML='<h2>答案 · '+esc(s.word)+'</h2>'+(s.win?esc(s.win)+' 猜中了！':'本轮无人猜中')
 else if(artist)setupPad()
 else control.innerHTML='<form class=row onsubmit="event.preventDefault();if(answer.value.trim())send(\'guess\',{text:answer.value});answer.value=\'\'"><input id=answer autocomplete=off maxlength=40 placeholder="猜猜画的是什么？"><button>发送</button></form>'
 }
 if(s.phase==='play'&&artist&&s.win){const skip=document.querySelector('.tools button:last-child');if(skip)skip.hidden=true}
 if(s.phase==='play'&&s.solved&&$('answer'))control.textContent='✅ 你猜对了！+'+s.solved+' 分，等待其他玩家'
 $('time').textContent=s.left+' 秒'
 $('label').textContent=(s.turn+1)+'/'+p.length+' · '+(s.phase=='show'?'本轮结束':artist?'你画｜'+s.word:p[s.turn][0]+' 在画 · '+s.length+' 个字')
 if(rev!==s.rev){rev=s.rev;offset=0;ctx.clearRect(0,0,1000,600)}
 s.lines.forEach(paint);offset+=s.lines.length
 const list=p.map(([n,v],i)=>icons[i]+esc(n)+' '+v+'分').join('　')
 if($('roster').innerHTML!==list)$('roster').innerHTML=list
 let html=s.chat.map(([n,m])=>esc(n)+' · '+esc(m)).join('<br>')
 if(chat.innerHTML!==html){chat.innerHTML=html;chat.scrollTop=chat.scrollHeight}
}
function paint([c,w,x,y,...v]){ctx.lineWidth=w;ctx.lineJoin=ctx.lineCap='round';ctx.strokeStyle=palette[c];ctx.beginPath();ctx.moveTo(x,y);ctx.lineTo(x+.01,y);for(let i=0;i<v.length;i+=2)ctx.lineTo(v[i],v[i+1]);ctx.stroke()}
function flush(){if(points.length>=4||fresh&&points.length){send('ink',{new:fresh,v:[ink,ink===6?40:+$('widthSel').value,...points]});fresh=false;points=points.slice(-2)}}
function setupPad(){
 ink=0;control.innerHTML=`<div class=tools>${palette.map((c,i)=>`<button class="dot ${i?'':'on'}" style="background:${c}" onclick="document.querySelector('.on').classList.remove('on');this.classList.add('on');ink=${i}">${i===6?'擦':''}</button>`).join('')}<select id=widthSel><option value=4>细</option><option selected value=10>中</option><option value=20>粗</option></select><button onclick="send('undo')">撤销</button><button onclick="send('clear')">清空</button><button onclick="send('pass')">跳过</button></div>`
 let c=$('pad')
 function add(e){let b=c.getBoundingClientRect();points.push(...[1000*(e.clientX-b.left)/b.width,600*(e.clientY-b.top)/b.height].map(x=>Math.max(0,Math.min(1000,Math.round(x)))));paint([ink,ink===6?40:+widthSel.value,...points.slice(-4)]);if(points.length>=250)flush()}
 c.onpointerdown=e=>{if(active!==null)return;active=e.pointerId;c.setPointerCapture(active);points=[];fresh=true;add(e)}
 c.onpointermove=e=>{if(active===e.pointerId)add(e)}
 c.onlostpointercapture=e=>{if(active===e.pointerId){flush();points=[];active=null}}
}

setInterval(()=>{if(active!==null)flush()},120);
</script></html>

DOODLEFILE
cat >"$unit" <<UNIT
# doodle12-v1
[Unit]
Description=Doodle 12 game
After=network.target
[Service]
DynamicUser=yes
ExecStart=/usr/bin/python3 -B /opt/doodle12/game.py $port
NoNewPrivileges=yes
PrivateTmp=yes
ProtectSystem=strict
ProtectHome=yes
Restart=on-failure
MemoryMax=192M
TasksMax=96
[Install]
WantedBy=multi-user.target
UNIT
systemctl daemon-reload
systemctl enable --now doodle12.service
sleep 1
systemctl is-active --quiet doodle12.service
/usr/bin/python3 - "$port" <<'CHECK'
import http.client,sys
c=http.client.HTTPConnection('127.0.0.1',int(sys.argv[1]),timeout=5)
c.request('GET','/')
assert '横屏画布更大' in c.getresponse().read().decode()
CHECK
echo "本机自检通过，请访问 http://服务器公网IP:$port/ 。若无法访问，检查 TCP $port 放行规则。"
