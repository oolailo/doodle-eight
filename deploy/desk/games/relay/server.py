"""Drawing relay. All room operations run under the shared game lock."""
relay_rooms={}
RELAY_LIMIT=12
RELAY_TIMES={'draw':[30,60,90,120,180,300],'guess':[10,15,20,30,45,60,90,120]}

def relay_order(r):
 # Keep arrival order for host succession; only the relay follows seat order.
 return sorted(r['people'],key=lambda u:r['people'][u]['seat'])

def relay_seat(people,nick,now):
 free=set(range(RELAY_LIMIT))-{p['seat'] for p in people.values()}
 faces=set(range(RELAY_LIMIT))-{p['face'] for p in people.values()}
 return dict(nick=nick,seen=now,ready=False,invites={},seat=min(free),
             face=secrets.choice(sorted(faces)),id=secrets.token_hex(8))

def relay_member(d,token,name):
 room=relay_rooms.get(d.get('code'))
 require(room and name in room['people'] and not room['people'][name].get('away'),'请先进入房间')
 peer=next((u for u,p in room['people'].items() if p['id']==d.get('target') and p['nick']==d.get('nickname')),None)
 require(peer and peer!=name,'成员已变化，请重新选择')
 return peer

def relay_swap(people,user,now):
 p=people[user]
 swap=p.get('swap')
 if not swap:return None
 peer=people.get(swap['peer'])
 if swap['expires']<=now or not peer or peer.get('swap',{}).get('id')!=swap['id']:
  p.pop('swap',None)
  return None
 return swap

def relay_move(people,user,d,now):
 me=people[user]
 swap=relay_swap(people,user,now)
 if d['a']=='move':
  seat=d.get('seat')
  require(type(seat)==int and 0<=seat<RELAY_LIMIT and seat!=me['seat'] and not swap,'座位无效或正在换座')
  other=next((u for u,p in people.items() if p['seat']==seat),None)
  peer=people.get(other)
  require(d.get('target')==(peer['id'] if peer else None),'座位已变化，请重新选择')
  if not peer:
   me['seat']=seat
   return
  require(now-peer['seen']<15 and not relay_swap(people,other,now),'对方忙碌或离线')
  request=dict(id=secrets.token_hex(8),expires=now+20)
  me['swap']=dict(request,peer=other,incoming=False)
  peer['swap']=dict(request,peer=user,incoming=True)
 else:
  require(swap and swap['id']==d.get('request'),'换座请求已失效')
  peer=people[swap['peer']]
  if d['a']=='accept':
   require(swap['incoming'] and now-peer['seen']<15,'无法接受该请求')
   me['seat'],peer['seat']=peer['seat'],me['seat']
  del me['swap'],peer['swap']

def relay_settings(r,d):
 for field,choices in RELAY_TIMES.items():
  require(type(d.get(field)) is int and d[field] in choices,'请选择有效的画图和猜词时间')
 level=d.get('difficulty')
 require(type(level) is int and 0<=level<=100,'难度设置无效')
 cats=d.get('cats')
 available=relay_categories()
 require(type(cats) is list and 0<len(cats)<=len(available) and all(c in available for c in cats)
         and len(set(cats))==len(cats),'请至少选择一个可用分类，分类变更后请重新打开设置')
 r.update(draw=d['draw'],guess=d['guess'],difficulty=level,cats=None if len(cats)==len(available) else cats)

def relay_busy():
 return any(r['phase'] not in ('wait','done') and time.monotonic()-r['last']<90 for r in relay_rooms.values())

def relay_clean(now):
 for code,r in list(relay_rooms.items()):
  if now-r['last']>3600:
   del relay_rooms[code]
  elif r['phase']=='wait':
   for user,p in list(r['people'].items()):
    if now-p['seen']>90:del r['people'][user]
   if not r['people']:del relay_rooms[code]

def relay_host(r,now):
 return next((u for u,p in r['people'].items() if now-p['seen']<15),None)

def relay_lobby(name,friends=None):
 now=time.monotonic()
 relay_clean(now)
 rows=[]
 for code,r in relay_rooms.items():
  host=relay_host(r,now)
  if not host or r['phase']!='wait' or r['public']!=(friends is None):continue
  if friends is not None and not any(u in friends and now-p['seen']<15 for u,p in r['people'].items()):continue
  rows.append(dict(code=code,title=r['title'],host=r['people'][host]['nick'],count=len(r['people'])))
 return rows

def relay_resume(name):
 relay_clean(time.monotonic())
 return [dict(code=c,title=r['title'],phase=r['phase']) for c,r in relay_rooms.items()
         if name in r['people'] and not (r['phase']=='done' and r['people'][name].get('away'))]

def relay_presence(name,peers,now):
 for code,r in relay_rooms.items():
  for user,p in r['people'].items():
   f=peers.get(user)
   if not f or not f['accepted'] or now-p['seen']>=15:continue
   f['online']=True
   f['rooms'].append(dict(game='relay',gameName='画图接龙',code=code,title=r['title'],
    private=not r['public'],playing=r['phase']!='wait',full=len(r['people'])>=RELAY_LIMIT,
    invited=p['invites'].get(f['id'],0)>now and r['phase']=='wait',watching=False))

def relay_invite(req,d,friends,now):
 _,user=player_identity(req)
 r=relay_rooms.get(d.get('code'))
 require(r and r['phase']=='wait' and user in r['people'],'请先进入等待中的接龙房间')
 friend=next((x for x in friends if x['id']==d.get('id') and x['accepted']),None)
 require(friend and friend['name'] not in r['people'],'好友已在房间或关系已变化')
 invites=r['people'][user]['invites']
 require(invites.get(friend['id'],0)<=now+50,'刚刚已邀请，请稍后再试')
 invites[friend['id']]=now+60

def relay_phase(r,phase,now):
 r.update(phase=phase,answers={},stamp=secrets.token_hex(8),started=now)
 # Playback precedes the full 15-second verdict window.
 r['deadline']=now+({'review':3*r['steps']+15,'best':15}.get(phase,0))

def relay_works(r):
 c=r['index']
 chain=r['chains'][c]
 return [dict(key=f'{c}-{i}',by=chain[i]['by'],value=chain[i]['value'],title=chain[i-1]['value'])
         for i in range(1,len(chain),2) if chain[i]['value']]

def relay_art(value):
 # Same drawing commands as draw, scaled to an 800 x 480 board.
 require(type(value) is list and 1<=len(value)<=300,'请先作画，最多 300 笔')
 total=fills=0
 for line in value:
  require(type(line) is list and len(line)>=4 and all(type(v) is int and v>=0 for v in line),'画作格式有误')
  total+=len(line)
  c=line[0]
  if c==25:
   require(len(line)==7,'复制格式有误')
   _,x,y,w,h,dx,dy=line
   require(w and h and x+w<=800 and y+h<=480 and dx<=800 and dy<=480,'复制范围有误')
   continue
  require(1<=line[1]<=60 and len(line)%2==0 and max(line[2::2])<=800 and max(line[3::2])<=480,'画作格式有误')
  if c in (7,8,9,10,23,24):
   require(len(line)==8 and line[6]<19 and line[7]<=1,'图形格式有误')
   fills+=c==10
  else:require(c<=6 or 11<=c<=22,'画笔颜色有误')
 require(fills<=10 and total<=6000 and any(line[0] not in (6,25) for line in value),'请画出内容，或减少笔画')
 return value

def relay_record(r):
 rows=[]
 for index,user in enumerate(relay_order(r)):
  art=guesses=correct=yes=no=likes=best=0
  for c,chain in enumerate(r['chains']):
   for i,item in enumerate(chain[1:],1):
    if item['by']!=index:continue
    if not item['value'] and i!=len(chain)-1:continue
    if i%2:
     key=str(c)+'-'+str(i)
     art+=1
     likes+=r['votes'].get(key,0)
     best+=int(key in r['winners'])
    else:
     guesses+=1
     if i!=len(chain)-1:continue
     a,b=r['results'][c]
     yes+=a;no+=b;correct+=int(a>b)
  rows.append([user,art,guesses,correct,yes,no,likes,best])
 ref=secrets.token_hex(16)
 with mail:
  unsettled[ref]=dict(op='relay_result',id=ref,ts=int(time.time()),players=rows)
  mail.notify_all()

def relay_finish_task(r,i,value):
 task=r['tasks'][i]
 r['chains'][task['book']].append(dict(by=i,value=value))
 task.update(step=task['step']+1,deadline=None,stamp=secrets.token_hex(8))

def relay_dispatch(r,now):
 # Every seat receives books in order from the same neighbour. A completed
 # entry stays on its chain until both the receiving seat and input are ready.
 for i,task in enumerate(r['tasks']):
  if task['deadline'] is not None and now>=task['deadline']:
   relay_finish_task(r,i,None)
 if all(t['step']==r['steps'] for t in r['tasks']):
  r['step']=r['steps']
  relay_phase(r,'review',now)
  return
 for i,task in enumerate(r['tasks']):
  step=task['step']
  if step==r['steps'] or task['deadline'] is not None:continue
  book=(i-step)%len(r['people'])
  if len(r['chains'][book])!=step+1:continue
  phase='guess' if step%2 else 'draw'
  task.update(book=book,phase=phase,deadline=now+r[phase],stamp=secrets.token_hex(8))

def relay_advance(r,now):
 phase=r['phase']
 if phase in ('wait','done'):return
 if phase=='play':return relay_dispatch(r,now)
 people=r['people']
 answers=r['answers']
 n=len(people)
 if len(answers)<n and now<r['deadline']:return
 if phase=='review':
  r['results'].append([sum(v==vote for v in answers.values()) for vote in (1,-1)])
  works=relay_works(r)
  if works:
   r['works']=works
   relay_phase(r,'best',now)
   return
 elif phase=='best':
  r['votes'].update(v for v in answers.values() if v!='skip')
 if r['index']+1<n:
  r['index']+=1
  relay_phase(r,'review',now)
  return
 votes=r['votes']
 top=max(votes.values(),default=0)
 tied=[key for key,count in votes.items() if count==top]
 r['winners']=[secrets.choice(tied)] if tied else []
 relay_record(r)
 relay_phase(r,'done',now)

def relay_submit(r,user,d,now):
 phase=r['phase']
 value=d.get('value')
 if phase=='play':
  i=relay_order(r).index(user)
  task=r['tasks'][i]
  require(task['deadline'] is not None and d.get('stamp')==task['stamp'],'本棒已结束或已提交')
  if task['phase']=='draw':value=relay_art(value)
  else:
   require(isinstance(value,str) and value.isprintable() and 1<=len(value.strip())<=32,'猜词需为 1–32 个字符')
   value=value.strip()
  relay_finish_task(r,i,value)
  return relay_dispatch(r,now)
 require(d.get('stamp')==r['stamp'] and user not in r['answers'],'本轮已结束或已提交')
 if phase=='review':
  require(now-r['started']>=3*r['steps'],'请看完本条接龙')
  require(type(value) is int and value in (1,-1),'请判断最终结果对错')
 elif phase=='best':
  me=relay_order(r).index(user)
  eligible={art['key'] for art in r['works'] if art['by']!=me}
  require(isinstance(value,str) and (value=='skip' or value in eligible),'请选择本题其他玩家的画作')
 else:raise ValueError('当前不能提交')
 r['answers'][user]=value
 relay_advance(r,now)

def relay_view(code,r,user,d,now):
 people=r['people']
 order=relay_order(r)
 me=order.index(user)
 phase=r['phase']
 host=relay_host(r,now)
 state=dict(code=code,title=r['title'],public=r['public'],phase=phase,me=me,host=host==user,hostIndex=order.index(host),
            players=[dict(nick=p['nick'],online=now-p['seen']<15,ready=p['ready'],seat=p['seat'],face=p['face'],id=p['id'])
                     for p in (people[u] for u in order)])
 if phase=='wait':
  swap=relay_swap(people,user,now)
  if swap:
   state['swap']=dict(id=swap['id'],incoming=swap['incoming'],nick=people[swap['peer']]['nick'])
  available=relay_categories()
  state.update(draw=r['draw'],guess=r['guess'],difficulty=r['difficulty'],times=RELAY_TIMES,
               available=available,cats=[c for c in available if r['cats'] is None or c in r['cats']])
  return state
 if phase=='play':
  task=r['tasks'][me]
  active=task['deadline'] is not None
  state.update(stamp=task['stamp'],step=task['step'],steps=r['steps'],submitted=False,
               phase=task['phase'] if active else 'pending',
               count=sum(t['step'] for t in r['tasks']),total=r['steps']*len(people))
  if not active:return state
  state['left']=max(0,int(task['deadline']-now+.999))
  chain=r['chains'][task['book']]
  if d.get('known')!=task['stamp']:state['prompt']=chain[-1]['value']
  if task['phase']=='guess':
   word=chain[-2]['value']
   if word and chain[-1]['value']:
    category=next((c for c in r['hint_categories'] if word in hints[c]),None)
    state['wordLength']=len(word)
    state['category']=category
    if category:
     state['subcategory']=hints[category][word]
  return state
 state.update(stamp=r['stamp'],step=r['step'],steps=r['steps'],index=r['index'],count=len(r['answers']),
              submitted=user in r['answers'],left=max(0,int(r['deadline']-now+.999)))
 if phase=='review':state['visible']=min(r['steps']+1,1+int((now-r['started'])/3))
 if d.get('known')==r['stamp']:return state
 if phase=='review':
  state['chain']=r['chains'][r['index']]
 elif phase=='best':
  state.update(works=r['works'],result=r['results'][-1],original=r['chains'][r['index']][0]['value'])
 else:
  state['works']=[]
  if r['winners']:
   key=r['winners'][0]
   c,i=map(int,key.split('-'))
   chain=r['chains'][c]
   state['works']=[dict(key=key,by=chain[i]['by'],value=chain[i]['value'],title=chain[i-1]['value'],likes=r['votes'][key])]
 return state

def relay_game(req,d):
 _,user=player_identity(req)
 now=time.monotonic()
 relay_clean(now)
 action=d['a']
 code=d.get('code')
 if action=='create':
  require(len(relay_rooms)<32,'房间已满')
  require(sum(user in r['people'] and r['phase']!='done' for r in relay_rooms.values())<3,'请先退出其他接龙房间')
  code=str(100000+secrets.randbelow(900000))
  while code in relay_rooms:code=str(100000+secrets.randbelow(900000))
  relay_rooms[code]=dict(title=nicknames[user]+'的接龙',public=d.get('public') is True,
                         phase='wait',people={},last=now,draw=90,guess=30,difficulty=50,cats=None)
 r=relay_rooms.get(code)
 require(r,'接龙房间已失效')
 people=r['people']
 if action in ('create','join') and user not in people:
  require(r['phase']=='wait' and len(people)<RELAY_LIMIT,'游戏已开始或房间已满')
  people[user]=relay_seat(people,nicknames[user],now)
 require(user in people,'座位已失效')
 people[user]['away']=False
 people[user]['seen']=r['last']=now
 relay_advance(r,now)
 host=relay_host(r,now)==user
 if action=='leave':
  if r['phase']=='wait':del people[user]
  else:people[user].update(seen=now-100,away=True)
  return {}
 if action in ('move','accept','cancel'):
  require(r['phase']=='wait','开局后不能换座')
  relay_move(people,user,d,now)
 elif action=='settings':
  require(host and r['phase']=='wait','只有房主可以在开局前修改设置')
  relay_settings(r,d)
 elif action=='ready':
  require(r['phase']=='wait','游戏已开始')
  people[user]['ready']=d.get('ready') is True
 elif action=='start':
  require(host and r['phase']=='wait' and len(people)>=3,'至少三人，由房主开局')
  require(all(now-p['seen']<15 and (u==user or p['ready']) for u,p in people.items()),'请等待所有玩家上线并准备')
  n=len(people)
  words=sample_words(n,r['cats'],r['difficulty'])
  for p in people.values():p.pop('swap',None)
  r['hint_categories']=r['cats'] or relay_categories()
  r.update(chains=[[dict(value=w)] for w in words],steps=n-n%2,step=0,index=0,results=[],votes=collections.Counter(),works=[],winners=[])
  r.update(phase='play',answers={},tasks=[dict(step=0,deadline=None) for _ in people])
  relay_dispatch(r,now)
 elif action=='submit':relay_submit(r,user,d,now)
 elif action=='again':
  require(host and r['phase']=='done','请等待房主再开一局')
  for u,p in list(people.items()):
   if now-p['seen']>=15:del people[u]
   else:p['ready']=False
  r.update(phase='wait',chains=[],answers={})
 else:require(action in ('join','create','poll'),'操作无效')
 return relay_view(code,r,user,d,now)
