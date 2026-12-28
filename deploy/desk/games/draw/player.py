def room_member(d,token,name):
 room=rooms.get(d.get('code'))
 require(room,'房间已失效')
 watch_seats(room,time.monotonic())
 players,watchers=room['players'],room['watchers']
 seat=players.get(d.get('key')) or watchers.get(d.get('key'))
 require(seat and seat['owner']==token and seat['account']==name,'请先进入房间')
 watching=d.get('kind')=='watch'
 group,field=(watchers,'id') if watching else (players,'order')
 peer=next((u for u in group.values() if u[field]==d.get('target')),None)
 require(peer and peer['name']==d.get('nickname'),'成员已变化，请重新选择')
 require(peer['account']!=name,'不能添加自己')
 return peer['account']

def invite_to_game(req,d,friends,now):
 friend=next((f for f in friends if f['id']==d.get('id') and f['accepted']),None)
 require(friend,'请先成为好友')
 check_seat(req,d)
 room=rooms[d['code']]
 require(room.get('removed',{}).get(friend['name'],0)<=now,'该好友暂时不能加入')
 seat=room['players'][d['key']]
 invites=seat.setdefault('invites',{})
 for k in list(invites):
  if invites[k]<=now:del invites[k]
 require(invites.get(friend['id'],0)<=now+50,'刚刚已邀请，请稍后再试')
 invites[friend['id']]=now+60

def draw_presence(name,peers,now):
 for code,r in rooms.items():
  players=[u for u in r['players'].values() if now-u['seen']<15]
  if not players or r.get('removed',{}).get(name,0)>now:continue
  playing=r['phase'] not in ('wait','done')
  count=sum(playing or now-u['seen']<=90 for u in r['players'].values())
  for u in players+list(r.get('watchers',{}).values()):
   f=peers.get(u.get('account'))
   if not f or not f['accepted'] or now-u['seen']>=15 or player_sessions.get(u['owner'],('',0))[1]<=now:continue
   f['online']=True
   f['rooms'].append(dict(game='draw',gameName='你画我猜',code=code,title=r['title'],private=not r['public'],playing=playing,
     invited=u.get('invites',{}).get(f['id'],0)>now,full=count>=12,watching='id' in u and 'order' not in u))

def lobby_rooms(account,friends=None):
 now=time.monotonic()
 rows=[]
 for code,r in rooms.items():
  if r.get('public')!=(friends is None) or r.get('removed',{}).get(account,0)>now:continue
  players=list(r['players'].values())
  online=[u for u in players if now-u['seen']<15]
  if not online:continue
  host=min(online,key=lambda u:u['order'])
  playing=r['phase'] not in ('wait','done')
  if not playing:players=[u for u in players if now-u['seen']<=90]
  seats=watch_seats(r,now)
  present=[]
  if friends is not None:
   present=[friends[u['account']] for u in online+list(r['watchers'].values())
            if u.get('account') in friends and now-u['seen']<15 and player_sessions.get(u['owner'],('',0))[1]>now]
   if not present:continue
  rows.append(dict(code=code,title=r['title'],host=host['name'],playing=playing,count=len(players),
                   friends=present,watching=sum(n is not None for n in seats),rounds=r['rounds'],
                   cycle=r['cycle'],ready=sum(u is not host and u.get('ready',False) for u in players)))
 return sorted(rows,key=lambda row:row['playing'])
# Called under the game lock. Never give the lobby a live seat key.
def recoverable(room,account,now):
 if not room or not account or room.get('removed',{}).get(account,0)>now:return
 for watching in (False,True):
  group=room.get('watchers' if watching else 'players',{})
  for key,u in group.items():
   if u.get('account')!=account:continue
   if watching:
    if now-u['seen']>30 or now-room['last']>=90 or not room['players']:return
    if player_sessions.get(u['owner'],('',0))[1]<=now:return
   elif room['phase'] in ('wait','done') and now-u['seen']>90:return
   return watching,group,key,u

def resume_list(account):
 now=time.monotonic()
 rows=[]
 for code,room in rooms.items():
  found=recoverable(room,account,now)
  if not found:continue
  watching,_,_,u=found
  if 'ticket' not in u:u['ticket']=secrets.token_hex(16)
  rows.append(dict(code=code,title=room['title'],watching=watching,seat=u['seat'],phase=room['phase'],
                   score=u.get('score',0),ticket=u['ticket']))
 return rows

def recover_seat(room,d,token,account):
 now=time.monotonic()
 found=recoverable(room,account,now)
 require(found,'原座位已失效，请重新加入')
 watching,group,old,u=found
 require(u.get('ticket') and d.get('ticket')==u['ticket'],'座位状态已变化，请刷新后重试')
 key=secrets.token_urlsafe(24)
 # Replace in place in the seating order so the active artist stays unchanged.
 entries=[(key if k==old else k,v) for k,v in group.items()]
 group.clear();group.update(entries)
 u.update(owner=token,seen=now,ticket=secrets.token_hex(16))
 if not watching:
  if old in room['votes']:room['votes'][key]=room['votes'].pop(old)
  for player in group.values():
   swap=player.get('swap')
   if swap and swap[0]==old:player['swap']=(key,*swap[1:])
  peer=voice_peers.pop((d['code'],old),None)
  if peer:peer.close()
 return dict(a='poll',code=d['code'],key=key,rev=-1,offset=0,requestArt=True)

def player_game(req,d):
 if d.get('a')=='vision':return api(d)
 token,account=player_identity(req)
 name=nicknames[account]
 room=rooms.get(d.get('code'))
 if room and room.get('removed',{}).get(account,0)>time.monotonic():
  require(False,'你已被房主移出，座位已失效。请在移出 5 分钟后再加入')
 if d['a']=='resume':
  d=recover_seat(room,d,token,account)
 elif room and d.get('key') and d['key'] not in room['players'] and d['key'] not in room.get('watchers',{}):
  if recoverable(room,account,time.monotonic()):
   raise ValueError('对局已在其他页面接管，本页座位已失效')
 if d['a']=='watch' or (room and d.get('key') in room.get('watchers',{})):
  return watch_game(room,d,token,name,account)
 if d.get('a') in ('create','join'):
  if d['a']=='create':require(type(d.get('public',True)) is bool,'房间类型无效')
  if room and d['a']=='join':
   seats=watch_seats(room,time.monotonic())
   require(all(u['account']!=account for u in room['watchers'].values()),'请先退出观战')
   require(name not in seats,'房间内已有相同昵称')
   require(not any(u['account']==account and time.monotonic()-u['seen']<=90 for u in room['players'].values()),'你已在本房间参加游戏')
  d['name']=name
 else:check_seat(req,d)
 if d['a']=='kick':
  remove_member(room,d,time.monotonic())
  d=dict(a='poll',code=d['code'],key=d['key'],rev=d.get('rev'),offset=d.get('offset',0))
 result=api(d)
 if d['a'] in ('create','join'):
  rooms[result['code']]['players'][result['key']].update(owner=token,account=account)
  if d['a']=='create':rooms[result['code']].update(public=d.get('public',True),title=name+'的房间')
 if result:
  room=rooms[result['code']]
  result['public']=room.get('public',False)
  result['title']=room['title']
  result['prepared']=[u['order'] for u in room['players'].values() if u.get('ready')]
  result['watchers']=watch_seats(room,time.monotonic())
  result['bullets']=recent_bullets(room)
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
 removed[members.pop(target)['account']]=now+300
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

def watch_game(room,d,token,name,account):
 now=time.monotonic()
 require(room and room['players'] and now-room['last']<90,'房间已失效')
 seats=watch_seats(room,now)
 watchers=room['watchers']
 key=d.get('key')
 if d['a']=='watch':
  require(all(u['account']!=account and u['name']!=name for u in room['players'].values()),'账号或昵称已在房间中')
  require(name not in seats and all(u['account']!=account for u in watchers.values()),'账号或昵称已在观战席')
  require(None in seats,'4 个观战席已满')
  key=secrets.token_urlsafe(24)
  watchers[key]=dict(owner=token,account=account,name=name,seen=now,seat=seats.index(None),id=secrets.token_hex(8))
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
 return dict(watching=True,title=room['title'],watchers=watch_seats(room,now),code=d['code'],key=key,
  phase=phase,turn=room['turn'],cycle=room['cycle'],rounds=room['rounds'],
  watchMe=watchers[key]['seat'],watchIds={u['seat']:u['id'] for u in watchers.values()},
  players=[[u['name'],u['score'],u['order']] for u in room['players'].values()],
  word=room['word'] if phase=='show' else '',category=room.get('category',''),
  left=max(0,int(room['until']-now+.99)),rev=room['rev'],lines=lines[offset:],
  win=room['win'],chat=room['chat'],bullets=recent_bullets(room))

def check_seat(req,d):
 token,_=player_identity(req)
 seat=rooms.get(d.get('code'),{}).get('players',{}).get(d.get('key'))
 require(seat and seat.get('owner')==token,'座位已失效')
