"""Six dice, simultaneous private hands, authoritative rolls and shared results."""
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

def dice_options(hand,locked):
 # Each bit identifies a physical die. Partition a selection into disjoint
 # scoring groups, always taking the lowest remaining bit first.
 groups={}
 for mask in range(1,64):
  if mask & locked:continue
  faces=sorted(v for i,v in enumerate(hand) if mask & (1<<i))
  face,n=faces[0],len(faces)
  if face==faces[-1]:
   if n==1 and face in (1,5):
    groups[mask]=(100 if face==1 else 50,f'单{face}')
   elif n>=3:
    groups[mask]=((1000 if face==1 else 100*face)*2**(n-3),f'{face}点×{n}')
  elif n>=5 and faces==list(range(face,face+n)):
   groups[mask]=(1500 if n==6 else 500 if face==1 else 750,f'{face}–{faces[-1]}顺子')
 plans={0:{(0,())}}
 options={}
 for mask in range(1,64):
  if mask & locked:continue
  ways=set()
  for part,(points,label) in groups.items():
   if not part & (mask & -mask) or part & mask!=part:continue
   for subtotal,labels in plans.get(mask^part,()):
    ways.add((points+subtotal,tuple(sorted(labels+(label,)))))
  if ways:
   plans[mask]=ways
   options[str(mask)]=[(score,' + '.join(labels)) for score,labels in sorted(ways,reverse=True)]
 return options

def dice_throw(p):
 for i in range(6):
  if not p['locked'] & (1<<i):p['hand'][i]=secrets.randbelow(6)+1
 p['rolls']+=1
 p['options']=dice_options(p['hand'],p['locked'])
 if not p['options']:
  p.update(points=0,bust=True,confirmed=True)

def dice_label(p):
 if p['bust']:return '爆骰 · 本轮清零'
 return ' / '.join(p['groups'])

def dice_start(r):
 r.update(phase='play',round=r['round']+1,stamp=secrets.token_hex(8))
 for p in r['people'].values():
  p.update(hand=[0]*6,rolls=0,confirmed=False,points=0,locked=0,hot=[],subtotal=0,groups=[],options={},bust=False)

def dice_reveal(r):
 rows=[]
 for p in r['people'].values():
  points,label=p['points'],dice_label(p)
  p['history'].append(points)
  p['score']=sum(p['history'])
  rows.append(dict(id=p['id'],nick=p['nick'],hand=p['hand'][:],points=points,label=label,hot=p['hot'][:],subtotal=0 if p['bust'] else p['subtotal'],score=p['score'],history=p['history'][:]))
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
  ps[user]=dict(id=secrets.token_hex(8),seat=seat,nick=nicknames[user],seen=now,ready=False,score=0,history=[],invites={})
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
   if not me['rolls']:
    require(a=='roll','请先摇骰')
    dice_throw(me)
   else:
    indices=d.get('indices')
    require(type(indices)==list and 1<=len(indices)<=6 and all(type(i)==int and 0<=i<6 for i in indices)
            and len(set(indices))==len(indices),'请选择计分骰子')
    mask=sum(1<<i for i in indices)
    plans=me['options'].get(str(mask),[])
    choice=d.get('choice',0)
    require(type(choice)==int and 0<=choice<len(plans),'所选骰子不能这样计分')
    points,label=plans[choice]
    me['locked']|=mask
    me['points']+=points
    me['subtotal']+=points
    me['groups'].append(label)
    if a=='confirm':
     me.update(confirmed=True,options={})
    else:
     if me['locked']==63:
      me['hot'].append(dict(hand=me['hand'][:],points=me['subtotal'],label=dice_label(me)))
      me.update(locked=0,groups=[],subtotal=0)
     dice_throw(me)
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
    else:p.update(score=0,history=[],ready=False,confirmed=False,hand=[],rolls=0)
  else:require(False,'未知操作')
 phase=r['phase']
 players=[dict(id=p['id'],seat=p['seat'],nick=p['nick'],score=p['score'],ready=p['ready'],
               bust=phase=='play' and p['bust'],live=p['points'] if phase=='play' and p['rolls'] else None,
               online=now-p['seen']<15,confirmed=p.get('confirmed',False)) for p in ps.values()]
 state=dict(code=code,title=r['title'],stamp=r['stamp'],phase=phase,round=r['round'],rounds=r['rounds'],
            players=players,me=me['id'],owner=ps[owner]['id'],host=host,
            canAbort=host and phase in ('play','reveal') and any(now-p['seen']>=30 for p in ps.values()))
 if phase=='play':
  state.update(hand=me['hand'][:],rolls=me['rolls'],points=me['points'],label=dice_label(me),
               locked=me['locked'],hot=me['hot'][:],options=me['options'])
 if phase in ('reveal','done'):state['results']=r['results']
 return state
