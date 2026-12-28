# Sessions live in the shared process. Keep database work outside the game lock.
player_sessions={}
nicknames={}
attempts=collections.deque()
last_lobby={}
password_changes={}

def revoke_sessions(name):
 password_changes[name]=time.monotonic()
 for key,(user,_) in list(player_sessions.items()):
  if user==name:
   del player_sessions[key]
   last_lobby.pop(key,None)

def selected_game(d):
 game=game_modules.get(d.get('game','draw'))
 require(game,'游戏不存在')
 return game

def account_rooms(name):
 return [dict(row,game=key) for key,game in game_modules.items() for row in game['resume'](name)]

def mark_online(token):
 now=time.monotonic()
 last_lobby[token]=now
 for key in list(last_lobby):
  if key not in player_sessions or now-last_lobby[key]>20:del last_lobby[key]

def friend_list(req,d):
 cmd=d.get('cmd','list')
 task=dict(op='player_friends',cmd=cmd,id=d.get('id'),nickname=d.get('nickname',''))
 with lock:
  token,name=player_identity(req)
  if cmd=='addMember':
   task.update(cmd='add',peer=selected_game(d)['member'](d,token,name))
 result=enqueue(dict(task,name=name))
 if 'error' in result:return result
 with lock:
  require(player_identity(req)==(token,name),'登录已变化')
  now=time.monotonic()
  if d.get('atHome'):mark_online(token)
  online={user for key,(user,expiry) in player_sessions.items()
          if expiry>now and now-last_lobby.get(key,-100)<20}
  friends=result['friends']
  if cmd=='invite':selected_game(d)['invite'](req,d,friends,now)
  peers={f.pop('name'):f for f in friends}
  for user,f in peers.items():
   if f['accepted']:f.update(online=user in online,rooms=[])
  if any(f['accepted'] for f in friends):
   for game in game_modules.values():game['presence'](name,peers,now)
  if d.get('badgeOnly'):
   return dict(count=sum(bool(any(x['invited'] for x in f['rooms'])) if f['accepted'] else f['incoming'] for f in friends))
  return result

def player_token(req):
 m=re.search(r'(?:^|; *)__Host-player=([0-9a-f]{64})(?:;|$)',req.headers.get('Cookie',''))
 return m[1] if m else ''

def player_account(req,d):
 require(req.headers.get('Origin')=='https://blueme-game.duckdns.org','请求来源有误')
 action=d['action']
 token=player_token(req)
 digest=hashlib.sha256(token.encode()).hexdigest()
 if action=='logout':
  if token:
   result=enqueue(dict(op='player_logout',digest=digest))
   require(result.get('ok'),'退出未完成，请重试')
  with lock:
   player_sessions.pop(token,None)
   last_lobby.pop(token,None)
  req.player_cookie=''
  return {'name':''}
 if action=='status' and token and token not in player_sessions:
  before=time.monotonic()
  restored=enqueue(dict(op='player_restore',digest=digest))
  if restored.get('error'):return restored
  if restored.get('name'):
   with lock:
    require(password_changes.get(restored['name'],0)<=before,'登录已失效，请重新登录')
    player_sessions[token]=(restored['name'],time.monotonic()+restored['expires']-time.time())
    nicknames[restored['name']]=restored['nickname']
  else:req.player_cookie=''
 if action=='friends':return friend_list(req,d)
 if action=='lobby':
  private=d.get('type')=='private'
  if private:
   with lock:_,owner=player_identity(req)
   result=enqueue(dict(op='player_friends',name=owner,cmd='list'))
   if 'error' in result:return result
   friends={f['name']:f['nickname'] for f in result['friends'] if f['accepted']}
  with lock:
   _,account=player_identity(req)
   mark_online(token)
   game=selected_game(d)
   if private:
    require(account==owner,'登录已变化')
    return dict(private=game['lobby'](account,friends),rooms=game['resume'](account))
   return dict(public=game['lobby'](account),rooms=game['resume'](account))
 if action in ('stats','rename'):
  with lock:
   _,name=player_identity(req)
  if action=='stats':return enqueue(dict(op='player_stats',name=name))
  result=enqueue(dict(op='player_rename',name=name,nickname=d.get('nickname')))
  if result.get('nickname'):
   with lock:nicknames[name]=result['nickname']
  return result
 now=time.monotonic()
 with lock:
  for k,(_,expiry) in list(player_sessions.items()):
   if expiry<=now:del player_sessions[k]
  if action=='status':
   name=player_sessions.get(token,('',0))[0]
   return dict(name=name,nickname=nicknames.get(name,''),rooms=account_rooms(name) if name else [])
  require(action in ('login','register','password'),'无效操作')
  if action=='password':
   _,name=player_identity(req)
   new=d.get('newPassword')
   require(isinstance(new,str) and 8<=len(new)<=128 and new.strip(),'新密码需为 8–128 个字符')
   require(new==d.get('confirmPassword'),'两次输入的新密码不一致')
  else:name=d['name'].strip()
  password=d['password']
  require(isinstance(password,str) and len(password)<=128 and len(name)<=10,'请检查账号名及密码长度')
  while attempts and attempts[0][0]<=now-60:attempts.popleft()
  require(len(attempts)<60 and sum(n==name.lower() for _,n in attempts)<6,'尝试过于频繁，请一分钟后再试')
  attempts.append((now,name.lower()))
 fresh=secrets.token_hex(32)
 if action=='password':
  result=enqueue(dict(op='player_password',name=name,password=password,newPassword=new,
                      previous=digest,digest=hashlib.sha256(fresh.encode()).hexdigest()))
  if result.get('ok'):
   with lock:
    require(password_changes.get(name,0)<=now,'登录已失效，请重新登录')
    revoke_sessions(name)
    for room in rooms.values():
     for group in ('players','watchers'):
      for seat in room.get(group,{}).values():
       if seat.get('owner')==token:seat['owner']=fresh
    player_sessions[fresh]=(name,time.monotonic()+86400)
    req.player_cookie=fresh
  return result
 result=enqueue(dict(op='player_'+action,name=name,password=password,nickname=d.get('nickname',name),
                     digest=hashlib.sha256(fresh.encode()).hexdigest(),previous=digest))
 if result.get('name'):
  with lock:
   require(password_changes.get(result['name'],0)<=now,'密码已更改，请重新登录')
   player_sessions.pop(token,None)
   req.player_cookie=fresh
   nicknames[result['name']]=result['nickname']
   player_sessions[req.player_cookie]=(result['name'],time.monotonic()+86400)
   result['rooms']=account_rooms(result['name'])
 return result

def player_identity(req):
 token=player_token(req)
 name,expiry=player_sessions.get(token,('',0))
 require(expiry>time.monotonic(),'登录已失效，请重新登录')
 return token,name
