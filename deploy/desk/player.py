# Sessions live only in the game process. Keep password work outside the game lock.
player_sessions={}
attempts=collections.deque()
def player_token(req):
 m=re.search(r'(?:^|; *)__Host-player=([0-9a-f]{64})(?:;|$)',req.headers.get('Cookie',''))
 return m[1] if m else ''

def player_account(req,d):
 require(req.headers.get('Origin')=='https://blueme-game.duckdns.org','请求来源有误')
 action=d['action']
 if action=='stats':
  with lock:
   _,name=player_identity(req)
  return enqueue(dict(op='player_stats',name=name))
 token=player_token(req)
 now=time.monotonic()
 with lock:
  for k,(_,expiry) in list(player_sessions.items()):
   if expiry<=now:del player_sessions[k]
  if action=='status':return {'name':player_sessions.get(token,('',0))[0]}
  if action=='logout':
   player_sessions.pop(token,None)
   req.player_cookie=''
   return {'name':''}
  require(action in ('login','register'),'无效操作')
  name=d['name'].strip()
  password=d['password']
  require(isinstance(password,str) and len(password)<=128 and len(name)<=10,'请检查用户名及密码长度')
  while attempts and attempts[0][0]<=now-60:attempts.popleft()
  require(len(attempts)<60 and sum(n==name.lower() for _,n in attempts)<6,'尝试过于频繁，请一分钟后再试')
  attempts.append((now,name.lower()))
 result=enqueue(dict(op='player_'+action,name=name,password=password))
 if result.get('name'):
  with lock:
   player_sessions.pop(token,None)
   req.player_cookie=secrets.token_hex(32)
   player_sessions[req.player_cookie]=(result['name'],time.monotonic()+86400)
 return result

def player_game(req,d):
 if d.get('a')=='vision':return api(d)
 token,name=player_identity(req)
 room=rooms.get(d.get('code'))
 if room and room.get('removed',{}).get(name,0)>time.monotonic():
  require(False,'你已被房主移出，座位已失效。请在移出 5 分钟后再加入')
 if d['a']=='watch' or (room and d.get('key') in room.get('watchers',{})):
  return watch_game(room,d,token,name)
 if d.get('a') in ('create','join'):
  if room and d['a']=='join':
   require(name not in watch_seats(room,time.monotonic()),'请先退出观战')
  d['name']=name
 else:check_seat(req,d)
 if d['a']=='kick':
  remove_member(room,d,time.monotonic())
  d=dict(a='poll',code=d['code'],key=d['key'],rev=d.get('rev'),offset=d.get('offset',0))
 result=api(d)
 if d['a'] in ('create','join'):
  rooms[result['code']]['players'][result['key']]['owner']=token
 if result:
  room=rooms[result['code']]
  result['watchers']=watch_seats(room,time.monotonic())
  result['bullets']=recent_bullets(room)
  if result['host']:
   result['watchIds']={u['seat']:u['id'] for u in room['watchers'].values()}
 return result

def remove_member(room,d,now):
 p=room['players']
 host=min((k for k,u in p.items() if now-u['seen']<15),key=lambda k:p[k]['order'],default=None)
 require(host==d['key'],'仅当前房主可移出成员')
 watch_seats(room,now)
 watching=d.get('kind')=='watch'
 members=room['watchers'] if watching else p
 target=next((k for k,u in members.items() if u['id' if watching else 'order']==d.get('target')),None)
 require(target and target!=host and members[target]['name']==d.get('name'),'成员已变化或不能移出自己')
 index=None if watching else list(p).index(target)
 removed=room.setdefault('removed',{})
 for n in list(removed):
  if removed[n]<=now:del removed[n]
 removed[members.pop(target)['name']]=now+300
 if watching:return
 for u in p.values():
  if u.get('swap') and u['swap'][0]==target:u.pop('swap')
 if room['phase'] in ('wait','done'):return
 room['votes'].pop(target,None)
 if len(p)<2 and not room['bot']:
  room.update(phase='wait',turn=-1,word='',lines=[],chat=[],job=None,until=0,rev=room['rev']+1)
  for u in p.values():u['score']=0
  return
 artist=room['turn']
 if index<=artist:room['turn']-=1
 if index==artist:
  room['job']=None
  advance_turn(room,now)
 elif room['phase']=='play' and all(i==room['turn'] or u['solved'] for i,u in enumerate(p.values())) and (not room['bot'] or room['bot']['solved']):
  room.update(phase='show',until=now+room['reveal'])

def watch_seats(room,now):
 watchers=room.setdefault('watchers',{})
 seats=[None]*4
 for k,u in list(watchers.items()):
  if now-u['seen']>30 or player_sessions.get(u['owner'],('',0))[1]<=now:
   del watchers[k]
  else:seats[u['seat']]=u['name']
 return seats

def watch_game(room,d,token,name):
 now=time.monotonic()
 require(room and room['players'] and now-room['last']<90,'房间已失效')
 seats=watch_seats(room,now)
 watchers=room['watchers']
 key=d.get('key')
 if d['a']=='watch':
  require(all(u['name']!=name for u in room['players'].values()),'你已在本房间参加游戏')
  require(name not in seats,'你已在该房间观战')
  require(None in seats,'4 个观战席已满')
  key=secrets.token_urlsafe(24)
  watchers[key]=dict(owner=token,name=name,seen=now,seat=seats.index(None),id=secrets.token_hex(8))
 else:
  require(key in watchers and watchers[key]['owner']==token,'观战席已失效')
  if d['a']=='leave':
   del watchers[key]
   return {}
  require(d['a']=='poll','观战期间只能观看')
  watchers[key]['seen']=now
 phase=room['phase']
 lines=[line for stroke in room['lines'] for line in stroke]
 offset=d.get('offset',0) if d.get('rev')==room['rev'] else 0
 return dict(watching=True,watchers=watch_seats(room,now),code=d['code'],key=key,
  phase=phase,turn=room['turn'],cycle=room['cycle'],rounds=room['rounds'],
  players=[[u['name'],u['score']] for u in room['players'].values()],
  word=room['word'] if phase=='show' else '',category=room.get('category',''),
  left=max(0,int(room['until']-now+.99)),rev=room['rev'],lines=lines[offset:],
  win=room['win'],chat=room['chat'],bullets=recent_bullets(room))

def player_identity(req):
 token=player_token(req)
 name,expiry=player_sessions.get(token,('',0))
 require(expiry>time.monotonic(),'登录已失效，请重新登录')
 return token,name

def check_seat(req,d):
 token,_=player_identity(req)
 seat=rooms.get(d.get('code'),{}).get('players',{}).get(d.get('key'))
 require(seat and seat.get('owner')==token,'座位已失效')
