texas_rooms={}

def texas_clean(now):
 for code,r in list(texas_rooms.items()):
  if now-r['last']>3600:
   del texas_rooms[code]
  elif r['phase'] in ('wait','done'):
   for u,p in list(r['people'].items()):
    if now-p['seen']>90:del r['people'][u]
   if not r['people']:del texas_rooms[code]

def texas_busy():
 return any(r['phase'] in ('play','reveal') and time.monotonic()-r['last']<90 for r in texas_rooms.values())

texas_lobby,texas_resume,texas_presence,texas_invite,texas_member=party_room_services(texas_rooms,texas_clean,'texas','德克萨斯')

def texas_game(req,d):
 _,user=player_identity(req)
 now=time.monotonic()
 texas_clean(now)
 a=d['a']
 code=d.get('code')
 if a=='create':
  require(len(texas_rooms)<32 and sum(user in x['people'] for x in texas_rooms.values())<3,'房间数量已达上限')
  code=str(100000+secrets.randbelow(900000))
  while code in texas_rooms:code=str(100000+secrets.randbelow(900000))
  texas_rooms[code]=dict(code=code,title=nicknames[user]+'的房间',public=d.get('public') is True,people={},
                        phase='wait',rounds=5,round=0,last=now,stamp=secrets.token_hex(8))
 r=texas_rooms.get(code)
 require(r,'房间已失效')
 ps=r['people']
 if a in ('create','join') and user not in ps:
  require(r['phase']=='wait' and len(ps)<8,'游戏已开始或房间已满')
  seat=min(set(range(8))-{p['seat'] for p in ps.values()})
  ps[user]=dict(id=secrets.token_hex(8),seat=seat,nick=nicknames[user],seen=now,ready=False,stack=1000,invites={})
 require(user in ps,'座位已失效')
 me=ps[user]
 me['seen']=r['last']=now
 owner=relay_host(r,now)
 host=owner==user
 if r['phase']=='play' and now>=r['deadline']:
  actor=ps[r['turn']]
  texas_move(r,'check' if actor['bet']>=r['price'] else 'fold',None,now)
 phase=r['phase']
 if a=='leave':
  if phase in ('play','reveal'):
   me['seen']=now-100
   if phase=='play' and user==r['turn']:texas_move(r,'fold',None,now)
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
    require(host and type(v)==int and 5<=v<=100 and v%5==0,'请房主选择 5 到 100 手，手数须为 5 的倍数')
    r.update(rounds=v,stamp=secrets.token_hex(8))
    for p in ps.values():p['ready']=False
   else:
    require(host and len(ps)>=2 and all(u==user or p['ready'] and now-p['seen']<15 for u,p in ps.items()),'请等待其他玩家准备')
    texas_start(r,now)
  elif a=='next':
   require(host and phase=='reveal','请等待房主开始下一手')
   texas_start(r,now)
  elif a=='again':
   require(host and phase=='done','请等待房主')
   r.update(phase='wait',round=0,stamp=secrets.token_hex(8))
   for k,p in list(ps.items()):
    if now-p['seen']>=30:del ps[k]
    else:p.update(stack=1000,ready=False)
  else:
   require(phase=='play' and user==r['turn'],'还没轮到你')
   texas_move(r,a,d.get('amount'),now)
 return texas_view(r,user,owner,now)

from itertools import combinations as texas_combinations
from collections import Counter as TexasCounter

def texas_five(cards):
 ranks=sorted((c%13+2 for c in cards),reverse=True)
 counts=sorted(((n,v) for v,n in TexasCounter(ranks).items()),reverse=True)
 pattern=[n for n,v in counts]
 kick=tuple(v for n,v in counts)
 flush=len({c//13 for c in cards})==1
 straight=5 if ranks==[14,5,4,3,2] else ranks[0] if len(counts)==5 and ranks[0]-ranks[-1]==4 else 0
 if straight and flush:return (8,straight)
 if pattern==[4,1]:return (7,*kick)
 if pattern==[3,2]:return (6,*kick)
 if flush:return (5,*kick)
 if straight:return (4,straight)
 return ({3:3,2:2 if pattern[1]==2 else 1,1:0}[pattern[0]],*kick)

def texas_rank(cards):
 return max(map(texas_five,texas_combinations(cards,5)))

def texas_pay(p,n):
 n=min(n,p['stack'])
 p['stack']-=n
 p['bet']+=n
 p['paid']+=n

def texas_start(r,now):
 ps=r['people']
 order=sorted((u for u,p in ps.items() if p['stack']),key=lambda u:ps[u]['seat'])
 prev=r.get('button',-1) if r['round'] else -1
 i=next((i for i,u in enumerate(order) if ps[u]['seat']>prev),0)
 order=order[i:]+order[:i]
 deck=list(range(52))
 secrets.SystemRandom().shuffle(deck)
 r.update(phase='play',round=r['round']+1,order=order,deck=deck,board=[],button=ps[order[0]]['seat'],
          price=10,step=10,pots=[],stamp=secrets.token_hex(8))
 for u,p in ps.items():
  p.update(cards=[deck.pop(),deck.pop()] if u in order else [],fold=u not in order,
           paid=0,bet=0,acted=None,note='' if u in order else '观战',won=0,rank='',show=False)
 small=0 if len(order)==2 else 1
 for j,n in enumerate((5,10)):
  blind=order[small+j]
  texas_pay(ps[blind],n)
  ps[blind]['note']=('小盲','大盲')[j]
 texas_advance(r,blind,now)

def texas_live(r):
 return [u for u in r['order'] if not r['people'][u]['fold']]

def texas_can_raise(r,u):
 p=r['people'][u]
 return (p['acted'] is None or r['price']-p['acted']>=r['step']) and any(
  v!=u and r['people'][v]['stack'] for v in texas_live(r))

def texas_min_raise(r):
 # Split pots can leave stacks and all-in bets off the five-chip grid.
 return ((r['price']+r['step']+4)//5)*5

def texas_move(r,a,amount,now):
 u=r['turn']
 p=r['people'][u]
 need=r['price']-p['bet']
 if a=='fold':
  p.update(fold=True,note='弃牌')
 elif a=='check' or a=='call':
  require((a=='check')==(need==0),'请确认跟注金额')
  texas_pay(p,need)
  p['note']='跟注' if need else '过牌'
 elif a=='raise':
  cap=p['bet']+p['stack']
  require(texas_can_raise(r,u) and type(amount)==int and r['price']<amount<=cap and
          (amount==cap or (amount%5==0 and amount>=texas_min_raise(r))),'加注金额不合法')
  texas_pay(p,amount-p['bet'])
  p['note']='加注' if r['price'] else '下注'
  r.update(step=max(r['step'],amount-r['price']),price=amount)
 else:require(False,'未知操作')
 p['acted']=r['price']
 r['stamp']=secrets.token_hex(8)
 texas_advance(r,u,now)

def texas_advance(r,after,now):
 ps,order=r['people'],r['order']
 live=texas_live(r)
 active=[u for u in live if ps[u]['stack']]
 while len(live)>1:
  if len(active)==1:r['price']=max(ps[u]['bet'] for u in live)
  start=order.index(after)+1
  for u in order[start:]+order[:start]:
   p=ps[u]
   if u in active and (p['bet']<r['price'] or (len(active)>1 and p['acted'] is None)):
    r.update(turn=u,deadline=now+30)
    return
  if len(r['board'])==5:break
  r['board'].extend(r['deck'].pop() for _ in range(1 if r['board'] else 3))
  r.update(price=0,step=10)
  after=order[0]
  for u in live:ps[u].update(bet=0,acted=None,note='')
 texas_settle(r,live)

def texas_settle(r,live):
 ps=r['people']
 ranks={}
 for u in live:
  p=ps[u]
  if len(live)>1:
   score=texas_rank(p['cards']+r['board'])
   ranks[u]=score
   p.update(show=True,rank='皇家同花顺' if score==(8,14) else
            ('高牌','一对','两对','三条','顺子','同花','葫芦','四条','同花顺')[score[0]])
  else:ranks[u]=()
 # Each contribution layer is contested only by players who covered it.
 prev=0
 order=r['order'][1:]+r['order'][:1]
 for level in sorted({p['paid'] for p in ps.values() if p['paid']}):
  contributors=[u for u in order if ps[u]['paid']>=level]
  size=(level-prev)*len(contributors)
  prev=level
  eligible=[u for u in contributors if u in ranks]
  if len(contributors)==1 or not eligible:
   for u in contributors:ps[u]['stack']+=size//len(contributors)
   continue
  top=max(ranks[u] for u in eligible)
  winners=[u for u in eligible if ranks[u]==top]
  share,extra=divmod(size,len(winners))
  for i,u in enumerate(winners):
   amount=share+int(i<extra)
   ps[u]['stack']+=amount
   ps[u]['won']+=amount
  r['pots'].append(dict(size=size,winners=[ps[u]['nick'] for u in winners]))
 done=r['round']>=r['rounds'] or sum(p['stack']>0 for p in ps.values())<2
 r.update(phase='done' if done else 'reveal',turn=None,stamp=secrets.token_hex(8))

def texas_view(r,user,owner,now):
 ps=r['people']
 me=ps[user]
 waiting=r['phase']=='wait'
 playing=r['phase']=='play'
 rows=[]
 for u,p in sorted(ps.items(),key=lambda item:item[1]['seat']):
  row=dict(id=p['id'],nick=p['nick'],seat=p['seat'],online=now-p['seen']<15,ready=p['ready'],stack=p['stack'])
  if not waiting:
   row.update(cards=p['cards'][:] if u==user or p['show'] else [],dealer=p['seat']==r['button'],
              bet=p['bet'],fold=p['fold'],note=p['note'],won=p['won'],rank=p['rank'])
  rows.append(row)
 s=dict(code=r['code'],title=r['title'],phase=r['phase'],round=r['round'],rounds=r['rounds'],
        players=rows,me=me['id'],owner=ps[owner]['id'],host=user==owner,stamp=r['stamp'])
 if not waiting:
  s.update(board=r['board'][:],pots=r['pots'],pot=sum(p['paid'] for p in ps.values()) if playing else sum(x['size'] for x in r['pots']))
 if playing:
  s.update(turn=ps[r['turn']]['id'],seconds=max(0,int(r['deadline']-now+.99)))
  if user==r['turn']:
   cap=me['stack']+me['bet']
   s.update(call=min(me['stack'],r['price']-me['bet']),minimum=min(cap,texas_min_raise(r)),
            maximum=cap,canRaise=cap>r['price'] and texas_can_raise(r,user))
 return s
