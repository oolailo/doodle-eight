"""Five dice, simultaneous private hands, authoritative rolls and shared results."""
dice_rooms={}

def dice_clean(now):
 for code,r in list(dice_rooms.items()):
  if now-r['last']>3600:
   del dice_rooms[code]
  elif r['phase'] in ('wait','done'):
   for u,p in list(r['people'].items()):
    if now-p['seen']>90:del r['people'][u]
   if not r['people']:del dice_rooms[code]

def dice_busy():
 return any(r['phase'] in ('play','reveal') and time.monotonic()-r['last']<90 for r in dice_rooms.values())

dice_lobby,dice_resume,dice_presence,dice_invite,dice_member=party_room_services(dice_rooms,dice_clean,'dice','谁是骰子王')

def dice_score(hand):
 counts=collections.Counter(hand)
 if len(counts)==5 and max(hand)-min(hand)==4:
  return (500 if min(hand)==1 else 750),str(min(hand))+'–'+str(max(hand))+' 顺子'
 total=0
 parts=[]
 for face,n in sorted(counts.items(),key=lambda x:-x[1]):
  if n>=3:
   total+=(1000 if face==1 else 100*face)*2**(n-3)
   parts.append(str(face)+' 点×'+str(n))
  elif face in (1,5):
   total+=n*(100 if face==1 else 50)
   parts.append(str(face)+' 点×'+str(n))
 return total,' + '.join(parts) or '无计分组合'

def dice_start(r):
 r.update(phase='play',round=r['round']+1,stamp=secrets.token_hex(8))
 for p in r['people'].values():
  p.update(hand=[],rolls=0,confirmed=False)

def dice_reveal(r):
 rows=[]
 for p in r['people'].values():
  points,label=dice_score(p['hand'])
  p['score']+=points
  rows.append(dict(id=p['id'],nick=p['nick'],hand=p['hand'][:],points=points,label=label,score=p['score']))
 r.update(phase='done' if r['round']==r['rounds'] else 'reveal',
          results=sorted(rows,key=lambda x:-x['points']),stamp=secrets.token_hex(8))

def dice_game(req,d):
 _,user=player_identity(req)
 now=time.monotonic()
 dice_clean(now)
 a=d['a']
 code=d.get('code')
 if a=='create':
  require(len(dice_rooms)<32 and sum(user in x['people'] for x in dice_rooms.values())<3,'房间数量已达上限')
  code=str(100000+secrets.randbelow(900000))
  while code in dice_rooms:code=str(100000+secrets.randbelow(900000))
  dice_rooms[code]=dict(title=nicknames[user]+'的房间',public=d.get('public') is True,people={},
                        phase='wait',rounds=3,round=0,last=now,stamp=secrets.token_hex(8))
 r=dice_rooms.get(code)
 require(r,'房间已失效')
 ps=r['people']
 if a in ('create','join') and user not in ps:
  require(r['phase']=='wait' and len(ps)<8,'游戏已开始或房间已满')
  seat=min(set(range(8))-{p['seat'] for p in ps.values()})
  ps[user]=dict(id=secrets.token_hex(8),seat=seat,nick=nicknames[user],seen=now,ready=False,score=0,invites={})
 require(user in ps,'座位已失效')
 me=ps[user]
 me['seen']=r['last']=now
 owner=relay_host(r,now)
 host=owner==user
 phase=r['phase']
 if a=='leave':
  if phase in ('play','reveal'):me['seen']=now-100
  else:del ps[user]
  return {}
 if a not in ('create','join','poll'):
  require(d.get('stamp')==r['stamp'],'房间状态已改变，请重试')
  if a in ('rounds','ready','start'):
   require(phase=='wait','游戏已开始')
   if a=='ready':
    require(not host,'请房主开始游戏')
    me['ready']=not me['ready']
   elif a=='rounds':
    v=d.get('value')
    require(host and type(v)==int and 1<=v<=10,'请房主选择 1–10 轮')
    r.update(rounds=v,stamp=secrets.token_hex(8))
    for p in ps.values():p['ready']=False
   else:
    require(host and len(ps)>=2 and all(u==user or p['ready'] and now-p['seen']<15 for u,p in ps.items()),'请等待其他玩家准备')
    dice_start(r)
  elif a in ('roll','confirm'):
   require(phase=='play' and not me['confirmed'],'已锁定，等待开骰')
   require(d.get('rolls')==me['rolls'],'骰子已变化，请重新选择')
   if a=='roll':
    require(me['rolls']<3,'重投次数已用完')
    if not me['rolls']:me['hand']=[1+secrets.randbelow(6) for _ in range(5)]
    else:
     indices=d.get('indices')
     require(type(indices)==list and 1<=len(indices)<=5 and all(type(i)==int and 0<=i<5 for i in indices)
             and len(set(indices))==len(indices),'请选择要重投的骰子')
     for i in indices:me['hand'][i]=1+secrets.randbelow(6)
    me['rolls']+=1
   else:
    require(me['rolls'],'请先摇骰')
    me['confirmed']=True
    if all(p['confirmed'] for p in ps.values()):dice_reveal(r)
  elif a=='next':
   require(host and phase=='reveal','请等待房主开始下一轮')
   dice_start(r)
  elif a in ('again','abort'):
   require(host and (phase=='done' if a=='again' else phase in ('play','reveal') and
                    any(now-p['seen']>=30 for p in ps.values())),'暂时无法返回准备区')
   r.update(phase='wait',round=0,stamp=secrets.token_hex(8))
   r.pop('results',None)
   for u,p in list(ps.items()):
    if now-p['seen']>=30:del ps[u]
    else:p.update(score=0,ready=False,confirmed=False,hand=[],rolls=0)
  else:require(False,'未知操作')
 phase=r['phase']
 players=[dict(id=p['id'],seat=p['seat'],nick=p['nick'],score=p['score'],ready=p['ready'],
               online=now-p['seen']<15,confirmed=p.get('confirmed',False)) for p in ps.values()]
 state=dict(code=code,title=r['title'],stamp=r['stamp'],phase=phase,round=r['round'],rounds=r['rounds'],
            players=players,me=me['id'],owner=ps[owner]['id'],host=host,
            canAbort=host and phase in ('play','reveal') and any(now-p['seen']>=30 for p in ps.values()))
 if phase=='play':
  points,label=dice_score(me['hand'])
  state.update(hand=me['hand'][:],rolls=me['rolls'],points=points,label=label)
 if phase in ('reveal','done'):state['results']=r['results']
 return state
