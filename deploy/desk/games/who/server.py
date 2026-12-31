"""Identity cards. Only opaque card numbers travel over the wire."""
who_rooms={}
def who_clean(now):
 for code,r in list(who_rooms.items()):
  if now-r['last']>3600:
   del who_rooms[code]
  elif r['phase']!='play':
   for u,p in list(r['people'].items()):
    if now-p['seen']>90:del r['people'][u]
   if not r['people']:del who_rooms[code]

def who_busy():
 return any(r['phase']=='play' and time.monotonic()-r['last']<90 for r in who_rooms.values())

def who_lobby(name,friends=None):
 now=time.monotonic()
 who_clean(now)
 rows=[]
 for code,r in who_rooms.items():
  host=relay_host(r,now)
  if not host or r['phase']!='wait' or r['public']!=(friends is None):continue
  if friends is not None and not any(u in friends and now-p['seen']<15 for u,p in r['people'].items()):continue
  rows.append(dict(code=code,title=r['title'],host=r['people'][host]['nick'],count=len(r['people'])))
 return rows

def who_resume(name):
 who_clean(time.monotonic())
 return [dict(code=k,title=r['title'],phase=r['phase']) for k,r in who_rooms.items() if name in r['people']]

def who_presence(name,peers,now):
 for code,r in who_rooms.items():
  for u,p in r['people'].items():
   f=peers.get(u)
   if not f or not f['accepted'] or now-p['seen']>=15:continue
   f['online']=True
   f['rooms'].append(dict(game='who',gameName='猜猜我是谁',code=code,title=r['title'],
    private=not r['public'],playing=r['phase']!='wait',full=len(r['people'])>=8,
    invited=p['invites'].get(f['id'],0)>now and r['phase']=='wait',watching=False))

def who_invite(req,d,friends,now):
 _,u=player_identity(req)
 r=who_rooms.get(d.get('code'))
 require(r and r['phase']=='wait' and u in r['people'],'请先进入等待房间')
 f=next((x for x in friends if x['id']==d.get('id') and x['accepted']),None)
 require(f and f['name'] not in r['people'],'好友已在房间或关系已变化')
 invites=r['people'][u]['invites']
 require(invites.get(f['id'],0)<=now+50,'刚刚已邀请')
 invites[f['id']]=now+60

def who_member(d,token,name):
 r=who_rooms.get(d.get('code'))
 require(r and name in r['people'],'请先进入房间')
 u=next((u for u,p in r['people'].items() if p['id']==d.get('target') and p['nick']==d.get('nickname')),None)
 require(u and u!=name,'成员已变化')
 return u

def who_finish(r):
 # Keep the result intact even if someone leaves the room after the reveal.
 rows=[dict(id=p['id'],nick=p['nick'],card=p['card'],guessed=p['guessed'],
            points=p['score']-p['start_score'],score=p['score']) for p in r['people'].values()]
 rows.sort(key=lambda p:-p['points'])
 for i,row in enumerate(rows):
  row['place']=i+1 if not i or rows[i-1]['points']!=row['points'] else rows[i-1]['place']
 r.update(phase='done',stamp=secrets.token_hex(8),ranking=rows)

def who_turn(r,now):
 remaining=sum(not p['guessed'] for p in r['people'].values())
 # A pass or timeout must not cycle back to the sole remaining player.
 if not remaining or r['final_turn']:
  who_finish(r)
  return
 while True:
  r['turn']+=1
  if r['turn']>=len(r['order']):
   r['turn']=0
   r['round']+=1
  if not r['people'][r['order'][r['turn']]]['guessed']:break
 r.update(final_turn=remaining==1,choosing=False,deadline=now+60,stamp=secrets.token_hex(8))

def who_game(req,d):
 _,user=player_identity(req)
 now=time.monotonic()
 who_clean(now)
 a=d['a']
 code=d.get('code')
 if a=='create':
  require(who_decks,'暂无可用图牌，请稍后重试')
  require(len(who_rooms)<32 and sum(user in x['people'] for x in who_rooms.values())<3,'房间数量已达上限')
  code=str(100000+secrets.randbelow(900000))
  while code in who_rooms:code=str(100000+secrets.randbelow(900000))
  who_rooms[code]=dict(title=nicknames[user]+'的房间',people={},last=now,phase='wait',selected=who_decks[:1],
                       public=d.get('public') is True,stamp=secrets.token_hex(8))
 r=who_rooms.get(code)
 require(r,'房间已失效')
 ps=r['people']
 if a in ('create','join') and user not in ps:
  require(r['phase']=='wait' and len(ps)<8,'游戏已开始或房间已满')
  ps[user]=dict(seat=min(set(range(8))-{x['seat'] for x in ps.values()}),nick=nicknames[user],id=secrets.token_hex(8),ready=False,invites={},score=0)
 require(user in ps,'座位已失效')
 me=ps[user]
 me['seen']=r['last']=now
 host=relay_host(r,now)==user
 while r['phase']=='play' and now>=r['deadline']:
  r['notice']='发言时间到'
  who_turn(r,r['deadline'])
 if r['phase']=='play' and any(not p['guessed'] and now-p['seen']<=15 for p in ps.values()) and now-ps[r['order'][r['turn']]]['seen']>15:
  r['notice']='玩家离线，跳过本次发言'
  for _ in r['order']:
   who_turn(r,now)
   if now-ps[r['order'][r['turn']]]['seen']<=15:break
 if r['phase']=='play' and d.get('known')==r['deal'] and 'flipRev' in d:
  rev,values=d['flipRev'],d.get('flips')
  require(type(rev)==int and 0<rev<2**53 and isinstance(values,list) and len(values)<=len(r['board'])
          and all(type(i)==int and 0<=i<len(r['board']) for i in values),'翻牌数据无效')
  if rev>me['flipRev'] and not (r['choosing'] and r['order'][r['turn']]==user):
   me.update(flips=set(values),flipRev=rev)
 if a=='leave':
  peer=voice_peers.pop(('who:'+code,me['id']),None)
  if peer:peer.close()
  if r['phase']=='play':me['seen']=now-100
  else:del ps[user]
  return {}
 if a in ('ready','deck','start'):
  require(r['phase']=='wait','游戏已开始')
  if a=='ready':me['ready']=not me['ready']
  else:
   require(host,'仅房主可操作')
   if a=='deck':
    values=d.get('value')
    if isinstance(values,str):values=[values]
    require(isinstance(values,list) and 0<len(values)<=len(who_decks) and
            all(isinstance(v,str) and v in who_sizes for v in values),'请选择有效题库')
    selected=[v for v in who_decks if v in values]
    if selected!=r['selected']:
     r['selected']=selected
     for p in ps.values():p['ready']=False
   else:
    require(len(ps)>=2 and all(u==user or p['ready'] and now-p['seen']<15 for u,p in ps.items()),'请等待其他玩家准备')
    order=list(ps)
    require(r['selected'] and all(v in who_sizes for v in r['selected']),'请重新选择题库')
    rng=secrets.SystemRandom()
    r['board']=who_deal(r['selected'],rng)
    r['pack_names']=list(who_decks)
    cards=rng.sample(range(len(r['board'])),len(order))
    for u,card in zip(order,cards):ps[u].update(start_score=ps[u]['score'],card=card,guessed=False,solved=False,flips=set(),flipRev=0)
    r.update(phase='play',order=order,final_turn=False,turn=-1,round=1,notice='',deal=secrets.token_hex(8))
    who_turn(r,now)
 elif a=='again':
  require(host and r['phase']=='done','请等待结算')
  r.pop('ranking',None)
  r.update(phase='wait',stamp=secrets.token_hex(8))
  for u,p in list(ps.items()):
   if now-p['seen']>=15:del ps[u]
   else:p.update(ready=False,guessed=False,solved=False)
 elif a not in ('poll','join','create'):
  require(r['phase']=='play','当前不在游戏中')
  mine=r['order'][r['turn']]==user
  v=d.get('value')
  if a=='flip':
   require(not (mine and r['choosing']),'请先取消猜题再翻牌')
   require(d.get('deal')==r['deal'] and type(v)==int and 0<=v<len(r['board']),'牌局已变化')
   me['flips'].symmetric_difference_update({v})
   me['flipRev']+=1
  else:
   require(d.get('stamp')==r['stamp'],'回合已变化')
   if a=='end':
    require(host,'仅房主可结束')
    who_finish(r)
   elif a=='cancel':
    require(mine and r['choosing'],'当前不能取消猜题')
    r.update(choosing=False,stamp=secrets.token_hex(8),notice=me['nick']+' 继续发言')
   elif a=='choose':
    require(mine and not r['choosing'],'当前不能确认猜题')
    require(len(me['flips'])<len(r['board']),'请先翻回至少一张牌')
    r.update(choosing=True,stamp=secrets.token_hex(8),notice=me['nick']+' 正在猜题')
   else:
    require(mine,'还没轮到你')
    require(a in ('guess','pass'),'操作无效')
    require((a=='guess')==r['choosing'],'请先点猜题' if a=='guess' else '请先取消猜题再跳过')
    result='跳过'
    if a=='guess':
     require(type(v)==int and 0<=v<len(r['board']) and v not in me['flips'],'请先翻回这张牌')
     require(not me['guessed'],'本局已猜过')
     me['guessed']=True
     me['solved']=v==me['card']
     result='答错，本局机会已用完'
     if me['solved']:
      # The current player is already included in the correct-answer count.
      place=sum(p['solved'] for p in ps.values())
      points=len(r['order'])-place+1
      me['score']+=points
      result=f'第{place}个猜对！ +{points} 分'
    r['notice']=me['nick']+' · '+result
    who_turn(r,now)
 phase=r['phase']
 players=[dict(seat=p['seat'],voice=('who:'+code,p['id']) in voice_peers,id=p['id'],nick=p['nick'],ready=p['ready'],online=now-p['seen']<15,score=p['score'],
               guessed=p.get('guessed',False),solved=p.get('solved',False),card=p['card'] if phase=='done' or phase=='play' and u!=user else None)
          for u,p in ps.items()]
 if phase=='wait':
  available=[v for v in who_decks if v in r['selected']] or who_decks[:1]
  if available!=r['selected']:
   r['selected']=available
   for p in ps.values():p['ready']=False
 pack_names=list(who_decks) if phase=='wait' else r['pack_names']
 state=dict(code=code,title=r['title'],phase=phase,host=host,me=me['id'],players=players,
            decks=pack_names,selected=r['selected'][:],owner=ps[relay_host(r,now)]['id'],deck=pack_names.index(r['selected'][0]) if r['selected'] else -1,stamp=r['stamp'])
 if phase=='done':state.update(ranking=r['ranking'],round=r['round'])
 if phase=='wait':state.update(sizes=dict(who_sizes))
 else:
  state['deal']=r['deal']
  if d.get('known')!=r['deal']:state['board']=r['board']
 if phase=='play':
  state.update(finalTurn=r['final_turn'],choosing=r['choosing'],turn=ps[r['order'][r['turn']]]['id'],round=r['round'],deal=r['deal'],flips=sorted(me['flips']),flipRev=me['flipRev'],
               left=int(r['deadline']-now+.999),notice=r['notice'])
 return state
