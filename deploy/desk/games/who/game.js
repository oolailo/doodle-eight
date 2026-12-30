const $=id=>document.getElementById(id)
const esc=v=>String(v??'').replaceAll('&','&amp;').replaceAll('<','&lt;').replaceAll('>','&gt;')
const decks=[
 '🐶狗 🐱猫 🐭老鼠 🐰兔子 🦊狐狸 🐻熊 🐼熊猫 🐨考拉 🐯老虎 🦁狮子 🐮牛 🐷猪 🐸青蛙 🐵猴子 🐔鸡 🐧企鹅 🐦小鸟 🦆鸭子 🦉猫头鹰 🦇蝙蝠 🐺狼 🐴马 🦄独角兽 🐝蜜蜂 🦋蝴蝶 🐌蜗牛 🐢乌龟 🐍蛇 🐙章鱼 🐬海豚 🐘大象 🦒长颈鹿',
 '🍎苹果 🍐梨 🍊橘子 🍋柠檬 🍌香蕉 🍉西瓜 🍇葡萄 🍓草莓 🍒樱桃 🍑桃子 🍍菠萝 🥝猕猴桃 🍅番茄 🥑牛油果 🍆茄子 🥕胡萝卜 🌽玉米 🥦西兰花 🍞面包 🥚鸡蛋 🧀奶酪 🍔汉堡 🍟薯条 🍕披萨 🍜面条 🍣寿司 🥟饺子 🍦冰淇淋 🍩甜甜圈 🎂蛋糕 🍫巧克力 🍿爆米花',
 '⌚手表 📱手机 💻电脑 📷相机 🔦手电筒 💡灯泡 📚书本 ✏️铅笔 ✂️剪刀 📏尺子 🔑钥匙 🔒锁 🔨锤子 🧲磁铁 🧸玩具熊 🧹扫帚 🧼肥皂 🧻卷纸 🪥牙刷 ☂️雨伞 🎒书包 👓眼镜 🧢帽子 👕短袖 👟运动鞋 🧦袜子 🧤手套 🧣围巾 🎧耳机 ⏰闹钟 🪑椅子 🛏️床'
].map(d=>d.split(' ').map(v=>v.match(/^([^\u4e00-\u9fff]+)(.+)$/u).slice(1)))
let session=null,state=null,failures=0,choosing=false
window.addEventListener('pagehide',()=>stopVoice())
function display(s){
 if(current?.stamp!==s.stamp)choosing=false
 if(session&&session.key!==s.me)stopVoice()
 current=s
 session={key:s.me,code:s.code}
 const me=s.players.find(p=>p.id===s.me), active=s.players.find(p=>p.id===s.turn)
 const wait=s.phase==='wait',play=s.phase==='play',mine=active===me,deck=decks[s.deck]
 $('playerPanel').hidden=$('playerLobby').hidden=true
 $('play').hidden=false
 voiceView({players:s.players.map(p=>[p.nick,null,null,p.seat]),voices:s.players.filter(p=>p.voice).length})
 $('finish').hidden=!(s.host&&play)
 const last=JSON.stringify({...s,left:0,choosing})
 if($('play').dataset.last===last){if($('seconds'))$('seconds').textContent=s.left+'s';return}
 $('play').dataset.last=last
 const people=s.players.map(p=>{
  const face=p.card==null?(wait?faces[p.seat]:'❓'):deck[p.card].join(' ')
  return `<div class="person ${p===active?'active':''}"><strong>${face}</strong><span>${p===me?'我':esc(p.nick)}${p.voice?' 🎧':''}</span><small>${!p.online?'离线':wait?(p.ready?'已准备':'在座'):p.solved?'已猜中 · ':''} ${p.score}分</small></div>`
 }).join('')
 let html=`<div class="row"><b>${esc(s.title)} · ${s.code}</b><small>${s.players.length}/8 人 · ${s.decks[s.deck]}</small></div>`
 if(wait)html+=`<h2>选择题库</h2><div class="packs">${s.decks.map((n,i)=>`<button data-pack="${i}" class="${i===s.deck?'gold':''}" ${s.host?'':'disabled'}>${decks[i][0][0]} ${n}</button>`).join('')}</div><p>每套 32 张 · 每人 60 秒 · 开麦后轮流提问</p>`
 if(!wait&&!play)html+='<h2>身份揭晓</h2>'
 html+='<div class="people">'+people+'</div>'
 if(wait){
  const can=s.players.length>=2&&s.players.every(p=>p===me||p.ready&&p.online)
  html+=`<div class="row"><button onclick="showFriends()">邀请好友</button><button class="gold" data-act="${s.host?'start':'ready'}" ${s.host&&!can?'disabled':''}>${s.host?(can?'开始游戏':'等待玩家准备'):me.ready?'取消准备':'准备'}</button></div>`
 }else if(play){
  html+=`<div class="turn"><div class="row"><b>第 ${s.round} 轮 · ${mine?'轮到我':esc(active.nick)}提问</b><b id="seconds">${s.left}s</b></div>
   <div class="row"><small>${choosing?'点正面牌直接提交':mine?'开麦提问 · 点牌排除':'请用语音回答是或否'}</small>${mine?'<button data-act="pass">跳过</button><button class="gold" data-act="choose">'+(choosing?'取消猜题':'猜题')+'</button>':''}</div></div>
   <div class="row"><small>${esc(s.notice)}</small><small>剩 ${32-s.flips.length} / 32 张</small></div>
   <div class="cards ${choosing?'choosing':''}">${deck.map(([pic,name],i)=>s.flips.includes(i)?
    `<button class="back" data-card="${i}" aria-label="恢复第${i+1}张" ${choosing?'disabled':''}>✦</button>`:
    `<button data-card="${i}"><span>${pic}</span>${name}</button>`).join('')}</div>`
 }else if(s.host)html+='<button class="primary" data-act="again">再来一局</button>'
 $('play').innerHTML=html+'<div class="row foot"><button data-act="leave">离开房间</button>' + '</div>'
}
$('play').onclick=e=>{
 const b=e.target.closest('button')
 if(!b||pending)return
 const {pack,card,act:a}=b.dataset
 if(pack!=null)return act('deck',{value:current.decks[+pack]})
 if(card!=null)return act(choosing?'guess':'flip',{value:+card,deal:current.deal})
 if(a==='choose'){choosing=!choosing;return display(current)}
 if(a==='leave'&&current.phase==='play'&&!confirm('暂离后计时继续，可从大厅返回。'))return
 if(a)act(a)
}

$('finish').onclick=()=>{
 if(confirm('结束本局并揭晓所有身份？')){
  $('help').close()
  act('end')
 }
}
