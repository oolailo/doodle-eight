def party_room_services(registry,clean,game_id,title,capacity=8):
 def lobby(name,friends=None):
  now=time.monotonic()
  clean(now)
  rows=[]
  for code,r in registry.items():
   host=relay_host(r,now)
   if not host or r['phase']!='wait' or r['public']!=(friends is None):continue
   if friends is not None and not any(u in friends and now-p['seen']<15 for u,p in r['people'].items()):continue
   rows.append(dict(code=code,title=r['title'],host=r['people'][host]['nick'],count=len(r['people']),capacity=capacity))
  return rows

 def resume(name):
  clean(time.monotonic())
  return [dict(code=k,title=r['title'],phase=r['phase']) for k,r in registry.items() if name in r['people']]

 def presence(name,peers,now):
  for code,r in registry.items():
   for u,p in r['people'].items():
    f=peers.get(u)
    if not f or not f['accepted'] or now-p['seen']>=15:continue
    f['online']=True
    f['rooms'].append(dict(game=game_id,gameName=title,code=code,title=r['title'],
     private=not r['public'],playing=r['phase']!='wait',full=len(r['people'])>=capacity,
     invited=p['invites'].get(f['id'],0)>now and r['phase']=='wait',watching=False))

 def invite(req,d,friends,now):
  _,u=player_identity(req)
  r=registry.get(d.get('code'))
  require(r and r['phase']=='wait' and u in r['people'],'请先进入等待房间')
  f=next((x for x in friends if x['id']==d.get('id') and x['accepted']),None)
  require(f and f['name'] not in r['people'],'好友已在房间或关系已变化')
  invites=r['people'][u]['invites']
  require(invites.get(f['id'],0)<=now+50,'刚刚已邀请')
  invites[f['id']]=now+60

 def member(d,token,name):
  r=registry.get(d.get('code'))
  require(r and name in r['people'],'请先进入房间')
  u=next((u for u,p in r['people'].items() if p['id']==d.get('target') and p['nick']==d.get('nickname')),None)
  require(u and u!=name,'成员已变化')
  return u

 return lobby,resume,presence,invite,member
