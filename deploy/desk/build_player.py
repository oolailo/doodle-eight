from pathlib import Path
import json
base=Path(__file__).resolve().parent
path=base.parent/'release.json'
data=json.loads(path.read_text(encoding='utf8'))
g,h=data['game'],data['html']
def embed(text,start,end,file):
 return text[:text.index(start)]+(base/file).read_text(encoding='utf-8-sig')+'\n'+text[text.index(end):]
if data['version']==22:
 data['version']=23
 g=g.replace("  self.send_response(200)\n", """  self.send_response(200)
  if hasattr(self,'player_cookie'):
   age=86400 if self.player_cookie else 0
   self.send_header('Set-Cookie',f'__Host-player={self.player_cookie}; Path=/; Secure; HttpOnly; SameSite=Strict; Max-Age={age}')
   del self.player_cookie
""")
 g=g.replace("    with lock:result=api(d)","    if d.get('a')=='account':result=player_account(self,d)\n    else:\n     with lock:result=player_game(self,d)")
 h=h.replace('<article><h2>12 人联机局','<article><div id=playerPanel>正在检查登录状态…</div><div id=playerLobby hidden><h2>12 人联机局')
 h=h.replace('<input id=nick maxlength=10 placeholder="你的昵称">','').replace("{name:nick.value,code:","{code:").replace("send('create',{name:nick.value})","send('create')")
 h=h.replace('加入</button></div></article>','加入</button></div></div></article>').replace('输入昵称后加入','登录后加入')
 h='\n'.join('playerPanel()' if 'doodleNick' in l and 'getItem' in l else l for l in h.split('\n') if not ('doodleNick' in l and 'setItem' in l))
g=g.replace("elif self.path=='/feedback':result=feedback(d)", "elif self.path=='/feedback':\n    with lock:check_seat(self,d)\n    result=feedback(d)")
g=g.replace("   room=rooms[code];player=room['players'][key]", "   check_seat(req,d);room=rooms[code];player=room['players'][key]") if 'check_seat(req,d);room=' not in g else g
def source(file):return (base/file).read_text(encoding='utf-8-sig')
shared=source('users/account.js')+'\n'+source('users/friends.js')
catalog=json.loads(source('party/games.json'))
def template(name):
 return source(name).replace('/* THEME */',source('shared/theme.css')).replace('/* SHARED */',shared)
mix=source('shared/difficulty.js')
# Share the original game's palette and shape renderer with the relay canvas.
palette=h[h.index("palette=['#242333"):].splitlines()[0]
paint=h[h.index('function paint([c,w,x,y,'):h.index('function flush()',h.index('function paint([c,w,x,y,'))]
board=source('games/relay/board.js').replace('/* PALETTE */','const '+palette).replace('/* PAINT */',paint)
relay_js='\n'.join([mix,board,source('games/relay/settings.js'),source('games/relay/game.js'),source('games/relay/end.js')])
relay=template('games/relay/index.html').replace('/* STYLE */',source('games/relay/style.css')).replace('/* RELAY */',relay_js)
home=template('party/home.html').replace('/* CATALOG */',json.dumps(catalog,ensure_ascii=False).replace('<',r'\u003c'))
voice=h[h.index('let audio=null'):h.index("window.addEventListener('pagehide',()=>stopVoice())")]
voice=voice.replace('code:session.code,key:session.key',"game:'who',code:session.code,key:session.key")
bar=next(line for line in h.splitlines() if '<div id="voicebar"' in line)
who_js='\n'.join([voice,source('games/who/game.js'),source('games/who/lobby.js'),source('shared/room_lobby.js')])
who=template('games/who/index.html').replace('/* STYLE */',source('games/who/style.css')).replace('/* VOICEBAR */',bar).replace('/* WHO */',who_js)
g=g[:g.index('def voice(req):')]+source('shared/voice.py')+g[g.index('# Sessions live'):]
bluff_js=source('games/bluff/game.js')+'\n'+source('shared/room_lobby.js')
bluff=template('games/bluff/index.html').replace('/* STYLE */',source('games/bluff/style.css')).replace('/* BLUFF */',bluff_js)
bluff_server=source('games/bluff/server.py')+'\nBLUFF_PAGE='+repr(bluff)+'.encode()\n'
texas_js=source('games/texas/game.js')+'\n'+source('shared/room_lobby.js')
texas=template('games/texas/index.html').replace('/* STYLE */',source('games/texas/style.css')).replace('/* TEXAS */',texas_js)
texas_server=source('games/texas/server.py')+'\nTEXAS_PAGE='+repr(texas)+'.encode()\n'
dice_js=source('games/dice/game.js')+'\n'+source('shared/room_lobby.js')
dice=template('games/dice/index.html').replace('/* STYLE */',source('games/dice/style.css')).replace('/* DICE */',dice_js)
dice_server=source('games/dice/server.py')+'\nDICE_PAGE='+repr(dice)+'.encode()\n'
who_server=source('shared/rooms.py')+'\n'+source('games/who/catalog.py')+'\n'+source('games/who/server.py')
server=source('users/account.py')+'\n'+source('games/draw/player.py')+'\n'+source('shared/words.py')+'\n'+source('games/relay/server.py')+'\nRELAY_PAGE='+repr(relay)+'.encode()\n'+who_server+'\nWHO_PAGE='+repr(who)+'.encode()\n'+dice_server+texas_server+bluff_server+source('party/routes.py')+'\nPARTY_HOME='+repr(home)+'.encode()\n'
g=g[:g.index('# Sessions live' if '# Sessions live' in g else 'class Handler(')]+server+g[g.index('class Handler('):]
h=h[:h.index('function playerPanel(' if 'function playerPanel(' in h else 'function home()')]+shared+'\n'+source('games/draw/player.html')+'\n'+h[h.index('function home()'):]
admin=(base/'admin.html').read_text(encoding='utf8')
g='\n'.join('ADMIN='+repr(admin) if line.startswith('ADMIN=') else line for line in g.split('\n'))
bridge=(base/'bridge.py').read_text(encoding='utf8')
g=g[:g.index('def manage(req,d):')]+bridge[bridge.index('def manage(req,d):'):]+'\n'+g[g.index('def weights(x):'):]
g=g.replace("if rooms.get(code) is not room", "if player.get('owner') not in player_sessions or rooms.get(code) is not room") if "player.get('owner') not in player_sessions" not in g else g
if data['version']<25:
 h=h.replace('12 人联机局</h2>','12 人联机局 · 4 个观战席</h2>')
 h=h.replace('>加入</button></div></div></article>',""">加入</button><button onclick="send('watch',{code:room.value.trim()})">👀 观战</button></div></div></article>""")
 h=h.replace('state=s;render(s);voiceView(s)','state=s;if(s.watching)renderWatch(s);else{render(s);voiceView(s)}')
 h=h.replace('JSON.stringify([p,s.result','JSON.stringify([p,s.watchers,s.result')
 h=h.replace('${seats(s,done)}','${seats(s,done)}${watchSeats(s)}')
 h=h.replace("const list=p.map(([n,v],i)=>","const list=watchSeats(s)+p.map(([n,v],i)=>")
if data['version']<26:
 g=g.replace("u.update(score=0,guessPoints=0,hits=0)","u.update(score=0,guessPoints=0,hits=0,likes=0)")
 g=g.replace(" if not likes or not r['lines']:return"," list(r['players'].values())[r['turn']]['likes']+=likes\n if not likes or not r['lines']:return")
 g=g.replace("def finish_match(r):","""# Keep results until the SQLite worker acknowledges the transaction.
unsettled={}
def finish_match(r):""")
 g=g.replace("rows=rows,best=r['best'],rounds=r['rounds']))","""rows=rows,best=r['best'],rounds=r['rounds']))
 with mail:
  ref=r['result']['id']
  unsettled[ref]=dict(op='match_result',id=ref,rounds=r['rounds'],
                      players=[[u['name'],u['score'],u['likes']] for u in r['players'].values()])
  mail.notify_all()""")
 g=g.replace('   if k in pending:pending.pop(k)[1]=v',"""   if k in unsettled and v.get('ok'):unsettled.pop(k)
   if k in pending:pending.pop(k)[1]=v""")
 g=g.replace('mail.wait_for(lambda:bool(pending),4)','mail.wait_for(lambda:bool(unsettled or pending),4)')
 g=g.replace("return {'tasks':{k:pending[k][0] for k in list(pending)[:20]}}","""tasks=dict(list(unsettled.items())[:8])
  tasks.update({k:pending[k][0] for k in list(pending)[:20]})
  return {'tasks':tasks}""")
if data['version']<27:
 g=g.replace("  if r['turn']+1==len(p):","""  advance_turn(r,t)
def advance_turn(r,t):
  p=r['players']
  if r['turn']+1==len(p):""")
 h=h.replace("k=s.phase+s.turn+'-'+s.cycle","k=s.phase+'-'+s.picture+'-'+s.cycle")
if data['version']<28:
 g=g.replace("  r['chat']=(r['chat']+[[AI if r['bot'] else '🎙 毒舌解说',random.choice(jokes[event])]])[-16:]",
             "  add_bullet(r,AI if r['bot'] else '🎙 毒舌解说',random.choice(jokes[event]),True)")
 start=g.index(" if a=='phrase':")
 g=g[:start]+" if a in ('phrase','bullet'):send_bullet(r,me,d,t)\n"+g[g.index(" if a=='vote':",start):]
 g=g.replace("r.update(best=None,art=None,result=None)","r.update(best=None,art=None,result=None,bullets=[])")
 h=h.replace('else{render(s);voiceView(s)}','else{render(s);voiceView(s)};bulletView(s)')
 g=g.replace('def quip(r,event):','# Bullet server\ndef quip(r,event):')
 h=h.replace('function home(){','// Bullet client\nfunction home(){')
 h=h.replace('</style>','</style><style id="bulletStyle"></style>',1)
g=embed(g,'# Bullet server','def quip(r,event):','games/draw/bullets.py') if '# Bullet server' in g else embed(g,'def add_bullet(','def quip(r,event):','games/draw/bullets.py')
h=embed(h,'// Bullet client' if '// Bullet client' in h else 'function home(){', 'function home(){','games/draw/bullets.js')
start=h.index('<style id="bulletStyle">')+len('<style id="bulletStyle">')
h=h[:start]+(base/'games/draw/bullets.css').read_text(encoding='utf-8-sig')+h[h.index('</style>',start):]
if data['version']<29:
 start=g.index(" if d.get('job'):",g.index('def agent('))
 g=g[:start]+" return process_vision(d,t,local)\nAI_CUTOFF=30\n"+g[g.index('def next_round('):]
 g=g.replace("r['tries']>=18 or r['next_ai']>=r['until']-1","r['next_ai']>=r['until']-AI_CUTOFF")
 g=g.replace("r['notice']='本题没看清'","r['notice']='等待猜题截止'")
 g=g.replace('limit=5,seen_guess','seen_guess').replace('errors=0,tries=0,attempts','errors=0,attempts')
 g=g.replace("r['until']=min(r['until'],t+9)","r.update(phase='show',until=t+r['reveal'])")
 g=g.replace(" if r['phase']=='play' and t>=r['until']:", """ if r['phase']=='play' and r['bot'] and not r['bot']['solved'] and not ai_window(r,t):
  r.update(job=None,notice='最后 30 秒，AI 已停猜')
 if r['phase']=='play' and t>=r['until']:""")
 h=h.replace('约每5秒看一次新画面，每题最多猜5次','约每 5 秒识图一次，剩余 30 秒停止猜题。绘画时间不超过 30 秒时不猜题')
if data['version']<31:
 g=g.replace("AI_CUTOFF=30","DEFAULT_AI_CUTOFF=60")
 g=g.replace("r['until']-AI_CUTOFF","r['until']-r['ai_cutoff']")
 g=g.replace("rooms[code]=dict(difficulty=50","rooms[code]=dict(ai_cutoff=DEFAULT_AI_CUTOFF,difficulty=50")
 g=g.replace("  r.update(think=think,duration=duration,", """  cutoff=d.get('ai_cutoff',r['ai_cutoff'])
  require(type(cutoff)==int and 0<=cutoff<=300,'AI 停猜时间应为 0 至 300 秒')
  r.update(ai_cutoff=cutoff,think=think,duration=duration,""")
 g=g.replace("return dict(voices=sum(", "return dict(ai_cutoff=r['ai_cutoff'],voices=sum(")
 g=g.replace("notice='最后 30 秒，AI 已停猜'", """notice=f"剩余 {r['ai_cutoff']} 秒时 AI 已停猜" """)
 g=g.replace("if r['bot'] and not r['bot']['solved'] and all(j==i", "if r['bot'] and not r['bot']['solved'] and not ai_window(r,t) and all(j==i")
 h=h.replace(" const tip='仅在游戏服务器识图 · 约每 5 秒识图一次，剩余 30 秒停止猜题。绘画时间不超过 30 秒时不猜题'", " const tip='仅在游戏服务器识图 · 约每 5 秒识图一次。'+aiTiming(s)")
 h=h.replace("function settings(s){","""function aiTiming(s){
 if(s.duration<=s.ai_cutoff+5)return '绘画时间不足，AI 不会猜题。请延长绘画时间或调低停猜秒数。'
 return s.ai_cutoff?'倒计时剩余 '+s.ai_cutoff+' 秒时 AI 停猜。':'AI 持续猜到本题结束。'
}
function settings(s){""")
 h=h.replace("'+s.reveal+' 秒</p>'","'+s.reveal+' 秒</p><p>'+aiTiming(s)+'</p>'")
 h=h.replace('<div>揭晓与反馈时间',"""<div><label>AI 停猜时间 <select id="aiCutoffSel" onchange="saveTimes()">'+opts([0,5,10,15,20,30,45,60,90,120,150,180,240],s.ai_cutoff).replace('>0 秒<','>猜到结束<')+'</select></label><br><small>'+aiTiming(s)+'</small></div><div>揭晓与反馈时间""")
 h=h.replace("send('settings',{rounds:", "send('settings',{ai_cutoff:+$('aiCutoffSel').value,rounds:")
g=embed(g,'DEFAULT_AI_CUTOFF=','def next_round(','games/draw/ai_turn.py')
if data['version']<32:
 h=h.replace("function home(){","function home(){\n resetConnection()")
 h=h.replace("function stopVoice(msg=''){","""let voiceRetry,voiceFailures=0
function retryVoice(){
 const key=session?.key
 const delay=Math.min(15,2**Math.min(voiceFailures+1,4))
 stopVoice('语音断开，自动重连中…',true)
 if(!key||state?.watching)return
 voiceFailures++
 $('exitV').hidden=false
 voiceRetry=setTimeout(()=>{
  if(session?.key!==key||sock)return
  if(failures||!navigator.onLine)retryVoice()
  else joinVoice()
 },delay*1000)
}
function stopVoice(msg='',retrying=false){
 clearTimeout(voiceRetry)
 if(!retrying)voiceFailures=0""")
 h=h.replace("if(ws===sock)stopVoice('已断开，点按重连')","if(ws===sock)retryVoice()")
 h=h.replace(" joined=true;$('joinV')"," voiceFailures=0;joined=true;$('joinV')")
h=embed(h,'function send(a,data=' if data['version']<32 else 'let failures=0,','const phrases=','games/draw/reconnect.js')
g=g.replace("players=[[u['name'],u['score'],u['likes']]","players=[[u['account'],u['score'],u['likes']]")
assert "players=[[u['account'],u['score'],u['likes']" in g
if data['version']<34:
 h=h.replace('function say(i){','// Answer viewport\nfunction say(i){')
 h=h.replace('</style>','</style><style id="answerViewport"></style>',1)
h=embed(h,'// Answer viewport' if '// Answer viewport' in h else '// Keep the canvas','function say(i){','games/draw/answer_viewport.js')
start=h.index('<style id="answerViewport">')+len('<style id="answerViewport">')
h=h[:start]+(base/'games/draw/answer_viewport.css').read_text(encoding='utf-8-sig')+h[h.index('</style>',start):]
if data['version']<36:
 g=g.replace(" if a=='start':",""" if a=='ready':
  require(key!=host and r['phase'] in ('wait','done') and type(d.get('value')) is bool,'当前不能修改准备状态')
  me['ready']=d['value']
 if a=='visibility':
  require(key==host and r['phase'] in ('wait','done') and type(d.get('public')) is bool,'仅房主可在开局前设置房间类型')
  r['public']=d['public']
 if a=='start':""")
 g=g.replace("  for u in list(p.values())+([r['bot']] if r['bot'] else []):\n   u.update(score=0", """  require(all(k==host or u.get('ready') for k,u in p.items()),'请等待所有玩家准备')
  for u in list(p.values())+([r['bot']] if r['bot'] else []):
   u.update(ready=False,score=0""")
 h=h.replace('JSON.stringify([p,s.watchers','JSON.stringify([p,s.prepared,s.public,s.watchers')
 h=h.replace("+(done?'<br>'+u[1]","+(u[5]?'':s.prepared.includes(u[4])?'<br><strong>✓ 已准备</strong>':'<br><small>未准备</small>')+(done?'<br>'+u[1]")
 i=h.index('<h2>12 人联机局',h.index('id=playerLobby'))
 j=h.index('</div></article>',i)
 h=h[:i]+'${lobbyMarkup()}'+h[j:]
 h=h.replace('${seats(s,done)}','${visibilityControls(s)}${seats(s,done)}')
 i=h.index("${s.host?",h.index("send('leave')\">离开房间"))
 h=h[:i]+'${readyControls(s,done)}'+h[h.index('</article>',i):]
h=embed(h,'function lobbyMarkup()' if 'function lobbyMarkup()' in h else 'function home(){','function home(){','games/draw/lobby.js')
if data['version']<37:
 g=g.replace("   return self.send(ADMIN.encode(),'text/html')","""   match=re.search(r'(?:^|; *)__Host-desk=([0-9a-f]{64})(?:;|$)',self.headers.get('Cookie',''))
   allowed=False
   if match:
    device=hashlib.sha256(match[1].encode()).hexdigest()
    allowed=enqueue(dict(op='status',device=device)).get('ok') is True
   return self.send((ADMIN if allowed else ADMIN_LOGIN).encode(),'text/html')""")
 g=g.replace("  if getattr(self,'issue',False):","  if getattr(self,'issue',False):\n   self.issue=False")
 g=g.replace("ADMIN=","ADMIN_LOGIN=''\nADMIN=",1)
login_page=(base/'admin_login.html').read_text(encoding='utf8')
g='\n'.join('ADMIN_LOGIN='+repr(login_page) if line.startswith('ADMIN_LOGIN=') else line for line in g.split('\n'))
assert 'ADMIN if allowed else ADMIN_LOGIN' in g and '弹幕聊天' not in h
if data['version']<38:
 g=g.replace("  list(p.values())[i]['score']+=1","""  artist=list(p.values())[i]
  artist['score']+=1
  if not r['win']:artist['draw_hits']+=1""")
 g=g.replace('hits=0,likes=0','hits=0,likes=0,draw_hits=0')
 g=g.replace("u['account'],u['score'],u['likes']]","u['account'],u['score'],u['likes'],u['hits'],u['draw_hits']]")
if data['version']<39:
 start=g.index(" name=list(r['players'].values())[r['turn']]['name']",g.index('def save_picture('))
 end=g.index('# Keep results',start)
 g=g[:start]+""" artist=list(r['players'].values())[r['turn']]
 if not r['best'] or likes>r['best']['likes']:
  r['best']=dict(likes=likes,works=[])
  r['art']=[]
 best=r['best']
 if likes!=best['likes'] or len(best['works'])>=5:return
 if any(w['name']==artist['name'] for w in best['works']):return
 best['works'].append(dict(name=artist['name'],word=r['word'],cycle=r['cycle'],turn=r['turn']+1))
 r['art'].append([v for line in r['lines'] for v in line])
"""+g[end:]
 g=g.replace("art=json.loads(r['art']) if result","art=r['art'] if result")
h=embed(h,'let recap=null','function playerPanel(','games/draw/awards.js')
if data['version']<40:
 g=g.replace(" if a=='visibility':", """ if a=='room_title':
  require(key==host and r['phase'] in ('wait','done'),'仅房主可在开局前修改房间名')
  title=d.get('title')
  require(isinstance(title,str) and 1<=len(title.strip())<=20 and title.isprintable(),'房间名需为 1–20 个可见字符')
  r['title']=title.strip()
 if a=='visibility':""")
 h=h.replace('s.prepared,s.public,','s.prepared,s.public,s.title,')
 h=h.replace('<h2>房间 ${s.code}', '<h2 style="overflow-wrap:anywhere">${esc(s.title)} · ${s.code}')
if data['version']<41:
 h=h.replace('playerPanel()\nroom.value','playerPanel(drawLobby,showStats)\nroom.value')
 h=h.replace('?v=desk22#','?game=draw#').replace('你画我猜 · 12 人派对','你画我猜 · 派对游戏').replace('🎨 涂鸦派对','🎨 派对游戏')
start=g.index('\n',g.index("   return self.send(b'busy'"))
g=g[:start]+"\n  self.send(party_page(self.path),'text/html')\n"+g[g.index(' def do_POST(self):',start):]
g=g.replace("with lock:result=player_game(self,d)","with lock:result=selected_game(d)['play'](self,d)")
if data['version']<42:
 h=h.replace('点空位直接换座，点玩家申请互换','点空位换座，点玩家添加好友或申请换座')
 h=h.replace("""${own||q||u&&!u[2]?'disabled':''} onclick="send('move',{seat:${i},target:${u?u[4]:0}})" """.strip(),
             """${own||(!u&&q)?'disabled':''} onclick="${u?"memberMenu('player',"+s.players.indexOf(u)+",true)":"send('move',{seat:"+i+",target:0})"}" """.strip())
 h=h.replace("icons[p[i][3]]+esc(n)+' '+v", "icons[p[i][3]]+memberName(s,'player',i)+' '+v")
assert "memberMenu('player'," in h and "icons[p[i][3]]+memberName" in h
if data['version']<49:
 g=g.replace("else 4096))", "else 32768 if self.path=='/game' else 4096))")
 g=g.replace("    busy=any(r['phase']", "    busy=relay_busy() or any(r['phase']")
h=h[:h.index('function splitMix(')]+mix+h[h.index('function previewMix('):]
g=embed(g,'def guess(r,me,s,t):','def choices(','games/draw/scoring.py')
if data['version']<52:
 g=g.replace('def next_round(r,t):\n','def next_round(r,t):\n r["all_bonus"]=0\n')
 g=g.replace("return dict(ai_cutoff=r['ai_cutoff'],voices=", "return dict(allBonus=r.get('all_bonus',0),ai_cutoff=r['ai_cutoff'],voices=")
 h=h.replace('每有一人猜中，画手加 1 分。','每有一人猜中，画手加 1 分。其他真人玩家全部猜中时，画手额外获得参赛人数的一半（向下取整，含画手，不含 AI 和观战者）。')
 h=h.replace("+' 猜中了！':'本题无人猜中')+feedbackButtons(s)", "+' 猜中了！':'本题无人猜中')+(s.allBonus?'<p>🎨 全员猜中，画手额外 +'+s.allBonus+' 分</p>':'')+feedbackButtons(s)")
if data['version']<53:
 g=g[:g.index('packs=')]+'''hints={}
banks={}
sizes={}
by_level=[{}, {}, {}]
'''+g[g.index('import hashlib,collections'):]
 g=g.replace(" with mail:\n  alive=time.monotonic()", " if 'bank' in d:load_bank(d['bank'])\n with mail:\n  alive=time.monotonic()")
 g=g.replace("return {'tasks':tasks}", "return {'tasks':tasks,'bankSize':sum(sizes.values())}")
 g=g.replace("mail.wait_for(lambda:bool(unsettled or pending),4)", "mail.wait_for(lambda:bool(unsettled or pending or not banks),4)")
if 'bankProbe' not in g:
 g=g.replace(" if 'bank' in d:load_bank", " if d.get('bankProbe'):return {'bankSize':sum(sizes.values())}\n if 'bank' in d:load_bank")
g=g.replace("load_bank(d['bank'])","load_bank(d['bank'],d.get('hidden',()))")
g=g.replace('busy=relay_busy() or any(', 'busy=relay_busy() or who_busy() or any(')
if data['version']<56:
 g=g.replace('else 32768 if self.path==', 'else 65536 if self.path=="/desk" else 32768 if self.path==')
 g=g.replace(" if d.get('bankProbe'):", " if 'whoChunk' in d:return who_chunk(d['whoChunk'])\n if d.get('bankProbe'):")
 g=g.replace("'bankSize':sum(sizes.values())}", "'bankSize':sum(sizes.values()),'whoRev':who_revision,'whoSize':sum(who_sizes.values())}")
if "if 'whoReply' in d:" not in g:
 g=g.replace(" if 'whoChunk' in d:", """ if 'whoReply' in d:
  with mail:
   box=pending.pop(d['whoReply'],None)
   if box:box[1]=d['value'];mail.notify_all()
  return {'ok':True}
 if 'whoChunk' in d:""")
g=g.replace('or dice_busy() or any(', 'or dice_busy() or texas_busy() or any(')
g=g.replace('or who_busy() or any(', 'or who_busy() or dice_busy() or any(')
g=g.replace('or texas_busy() or any(', 'or texas_busy() or bluff_busy() or any(')
data['version']=68
assert "'category_state','who_admin'" in g and 'whoChunk' in g
assert 'packs=' not in g and 'load_bank(d[' in g and 'bankSize' in g
assert 's.allBonus' in h and 'allBonus=r.get' in g and 'r["all_bonus"]=0' in g
if '  sync_categories(d)' not in g:
 g=g.replace("  hidden=set(d['hidden'])","  hidden=set(d['hidden'])\n  sync_categories(d)")
 g=g.replace("def draw(r,n):","def draw(r,n):\n refresh_categories(r)")
 g=g.replace(" r=rooms[code];p=r['players']\n if r['phase'] in ('wait','done'):"," r=rooms[code];p=r['players']\n available=refresh_categories(r)\n if r['phase'] in ('wait','done'):")
 g=g.replace("k=='all' or k in banks","k=='all' or k in available").replace("r['cats']=list(banks)","r['cats']=available").replace("len(cats)==len(banks)","len(cats)==len(available)")
 g=g.replace("sizes=sizes if r['phase']", "sizes={k:sizes[k] for k in available} if r['phase']")
 h=h.replace('s.difficulty,s.cats,s.swap','s.difficulty,s.cats,s.sizes,s.swap')
assert 'busy=relay_busy()' in g and "32768 if self.path=='/game'" in g
assert 'playerPanel(drawLobby,showStats)' in h and 'self.send(party_page(self.path)' in g
assert "artist['draw_hits']+=1" in g
assert "u['likes'],u['hits'],u['draw_hits']]" in g
assert '请等待所有玩家准备' in g and 'readyControls(s,done)' in h
assert 'aiCutoffSel' in h and "ai_cutoff=r['ai_cutoff']" in g
assert 'bulletView(s)' in h and "add_bullet(r,AI" in g
assert 'def advance_turn(r,t):' in g
assert 'tasks=dict(list(unsettled' in g and "['likes']+=likes" in g
assert "send('watch'" in h and 'if(s.watching)renderWatch(s)' in h
assert "result=selected_game(d)['play'](self,d)" in g and 'if hasattr(self,\'player_cookie\')' in g and 'nick.value' not in h
compile(g,'game.py','exec')
path.write_bytes(json.dumps(dict(data,game=g,html=h),ensure_ascii=False,separators=(',',':')).encode())
