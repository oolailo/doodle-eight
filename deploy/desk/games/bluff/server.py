bluff_rooms={}

def bluff_clean(now):
 for code,r in list(bluff_rooms.items()):
  if now-r['last']>3600:
   del bluff_rooms[code]
  elif r['phase'] in ('wait','done'):
   for u,p in list(r['people'].items()):
    if now-p['seen']>90:del r['people'][u]
   if not r['people']:del bluff_rooms[code]

def bluff_busy():
 return any(r['phase'] in ('play','reveal') and time.monotonic()-r['last']<90 for r in bluff_rooms.values())

bluff_lobby,bluff_resume,bluff_presence,bluff_invite,bluff_member=party_room_services(bluff_rooms,bluff_clean,'bluff','谁是唬牌王',capacity=4)

def bluff_game(req,d):
 _,user=player_identity(req)
 now=time.monotonic()
 bluff_clean(now)
 a=d['a']
 code=d.get('code')
 if a=='create':
  require(len(bluff_rooms)<32 and sum(user in x['people'] for x in bluff_rooms.values())<3,'房间数量已达上限')
  code=str(100000+secrets.randbelow(900000))
  while code in bluff_rooms:code=str(100000+secrets.randbelow(900000))
  bluff_rooms[code]=dict(code=code,title=nicknames[user]+'的房间',public=d.get('public') is True,people={},
                        phase='wait',round=0,last=now,stamp=secrets.token_hex(8))
 r=bluff_rooms.get(code)
 require(r,'房间已失效')
 ps=r['people']
 if a in ('create','join') and user not in ps:
  require(r['phase']=='wait' and len(ps)<4,'游戏已开始或房间已满')
  seat=min(set(range(4))-{p['seat'] for p in ps.values()})
  ps[user]=dict(id=secrets.token_hex(8),seat=seat,nick=nicknames[user],seen=now,ready=False,shots=0,place=0,invites={})
 require(user in ps,'座位已失效')
 me=ps[user]
 me['seen']=r['last']=now
 owner=relay_host(r,now)
 host=owner==user
 if r['phase'] in ('play','reveal') and now>=r['deadline']:
  if r['phase']=='reveal':
   if r['redeal']:bluff_start(r,now)
   else:bluff_continue(r,now)
  elif r['batch']:bluff_move(r,'accept',None,now)
  else:bluff_move(r,'put',[secrets.randbelow(len(ps[r['turn']]['hand']))],now)
 phase=r['phase']
 if a=='leave':
  if phase in ('play','reveal'):
   me['seen']=now-100
  else:del ps[user]
  return {}
 if a not in ('create','join','poll'):
  require(d.get('stamp')==r['stamp'],'房间状态已改变，请重试')
  if a in ('ready','start'):
   require(phase=='wait','游戏已开始')
   if a=='ready':
    require(not host,'请房主开始游戏')
    me['ready']=not me['ready']
   else:
    require(host and len(ps)>=2 and all(u==user or p['ready'] and now-p['seen']<15 for u,p in ps.items()),'请等待其他玩家准备')
    bluff_start(r,now)
  elif a=='again':
   require(host and phase=='done','请等待房主')
   r.pop('ranking',None)
   r.update(phase='wait',round=0,stamp=secrets.token_hex(8))
   for k,p in list(ps.items()):
    if now-p['seen']>=30:del ps[k]
    else:p.update(shots=0,place=0,ready=False)
  else:
   require(phase=='play' and user==r['turn'],'还没轮到你')
   bluff_move(r,a,d.get('indices'),now)
 return bluff_view(r,user,owner,now)

def bluff_start(r,now):
 ps=r['people']
 if not r['round']:
  for p in ps.values():p.update(pop_at=1+secrets.randbelow(6),shots=0,place=0,hand=[])
 order=sorted((u for u,p in ps.items() if not p['place']),key=lambda u:ps[u]['seat'])
 deck=list(range(18))*2
 secrets.SystemRandom().shuffle(deck)
 r.update(order=order,turn=order[0] if not r['round'] else r['turn'],
          round=r['round']+1,notice='',batch=[],shown=[])
 for u in order:
  ps[u].update(hand=[deck.pop() for _ in range(5)])
 r['target']=secrets.randbelow(4)
 bluff_continue(r,now)

def bluff_continue(r,now):
 r.update(phase='play',penalty=None,deadline=now+25,stamp=secrets.token_hex(8),batch=[],shown=[])

def bluff_move(r,a,indices,now):
 ps=r['people']
 user=r['turn']
 me=ps[user]
 if not r['batch']:
  hand=me['hand']
  require(a=='put' and type(indices)==list and 1<=len(indices)<=3 and
          all(type(i)==int and 0<=i<len(hand) for i in indices) and len(set(indices))==len(indices),'请选择 1–3 张手牌')
  batch=[hand[i] for i in indices]
  me['hand']=[v for i,v in enumerate(hand) if i not in indices]
  order=r['order']
  r.update(batch=batch,by=user,sender=me['nick'],turn=order[(order.index(user)+1)%len(order)],
           deadline=now+25,stamp=secrets.token_hex(8),notice='',shown=[])
  return
 require(a in ('accept','challenge'),'请选择相信或质疑')
 sender=ps[r['by']]
 last=not sender['hand']
 if a=='accept':
  r['notice']=me['nick']+' 选择相信'
  if last:
   r.update(phase='reveal',redeal=True,deadline=now+3,stamp=secrets.token_hex(8))
  else:bluff_continue(r,now)
  return
 honest=all(c>=16 or c//4==r['target'] for c in r['batch'])
 loser=me if honest else sender
 loser['shots']+=1
 popped=loser['shots']==loser['pop_at']
 order=r['order']
 if popped:
  loser.update(place=len(order),hand=[])
  if loser is me:r['turn']=order[(order.index(user)+1)%len(order)]
  order.remove(user if honest else r['by'])
 done=len(order)==1
 if done:ps[order[0]]['place']=1
 r.update(phase='done' if done else 'reveal',shown=r['batch'][:],
          penalty=dict(id=loser['id'],nick=loser['nick'],shots=loser['shots'],popped=popped),
          notice=me['nick']+(' 质疑失败，牌都是真的' if honest else ' 质疑成功，抓到唬牌'),
          redeal=last or popped,stamp=secrets.token_hex(8),deadline=now+5)

def bluff_view(r,user,owner,now):
 ps=r['people']
 phase=r['phase']
 rows=[dict(id=p['id'],nick=p['nick'],seat=p['seat'],online=now-p['seen']<15,ready=p['ready'],
            shots=p['shots'],place=p['place'],left=len(p.get('hand',[]))) for p in ps.values()]
 s=dict(code=r['code'],title=r['title'],phase=phase,round=r['round'],
        players=rows,me=ps[user]['id'],owner=ps[owner]['id'],host=user==owner,stamp=r['stamp'])
 if phase!='wait':
  s.update(penalty=r['penalty'],redeal=phase=='reveal' and r['redeal'],target=r['target'],hand=ps[user]['hand'][:],turn=ps[r['turn']]['id'] if r['turn'] in ps else None,
           count=len(r['batch']),shown=r['shown'][:],notice=r['notice'],
           by=r['sender'] if r['batch'] else '')
 if phase in ('play','reveal'):s['seconds']=max(0,int(r['deadline']-now+.99))
 if phase=='done':
  if 'ranking' not in r:r['ranking']=sorted(rows,key=lambda p:p['place'])
  s['ranking']=r['ranking']
 return s
