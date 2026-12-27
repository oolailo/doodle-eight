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
g=embed(g,'# Sessions live' if '# Sessions live' in g else 'class Handler(', 'class Handler(', 'player.py')
h=embed(h,'function playerPanel()' if 'function playerPanel()' in h else 'function home()', 'function home()', 'player.html')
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
data['version']=25
assert "send('watch'" in h and 'if(s.watching)renderWatch(s)' in h
assert 'result=player_game(self,d)' in g and 'if hasattr(self,\'player_cookie\')' in g and 'nick.value' not in h
compile(g,'game.py','exec')
path.write_bytes(json.dumps(dict(data,game=g,html=h),ensure_ascii=False,separators=(',',':')).encode())
