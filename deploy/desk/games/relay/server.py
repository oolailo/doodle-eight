"""Drawing relay. All room operations run under the shared game lock."""
relay_rooms={}
RELAY_LIMIT=8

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
 duration={'draw':90,'guess':30,'review':3*(r['steps']+1)+35,'best':45}
 r['deadline']=now+duration.get(phase,0)

def relay_art(value):
 # Each stroke is [colour, width, x, y, ...] on an 800 x 480 board.
 require(type(value) is list and 1<=len(value)<=300,'请先作画，最多 300 笔')
 total=0
 for line in value:
  require(type(line) is list and len(line)>=4 and len(line)%2==0 and
          all(type(v) is int and v>=0 for v in line) and line[0]<9 and line[1] in (4,9,18,32)
          and max(line[2::2])<=800 and max(line[3::2])<=480,'画作格式有误')
  total+=len(line)
 require(total<=6000 and any(line[0]!=8 for line in value),'请画出内容，或减少笔画')
 return value

def relay_record(r):
 rows=[]
 for index,user in enumerate(r['people']):
  art=guesses=correct=yes=no=likes=best=0
  for c,chain in enumerate(r['chains']):
   for i,item in enumerate(chain[1:],1):
    if item['by']!=index or not item['value']:continue
    if i%2:
     key=str(c)+'-'+str(i)
     art+=1
     likes+=r['votes'].get(key,0)
     best+=int(key in r['winners'])
    else:
     guesses+=1
     a,b=r['results'][c][i//2-1]
     yes+=a;no+=b;correct+=int(a>b)
  rows.append([user,art,guesses,correct,yes,no,likes,best])
 ref=secrets.token_hex(16)
 with mail:
  unsettled[ref]=dict(op='relay_result',id=ref,ts=int(time.time()),players=rows)
  mail.notify_all()

def relay_advance(r,now):
 phase=r['phase']
 if phase in ('wait','done'):return
 people=r['people']
 answers=r['answers']
 n=len(people)
 if len(answers)<n and now<r['deadline']:return
 if phase in ('draw','guess'):
  for i,user in enumerate(people):
   chain=r['chains'][(i-r['step'])%n]
   chain.append(dict(by=i,value=answers.get(user)))
  r['step']+=1
  if r['step']==r['steps']:relay_phase(r,'review',now)
  else:relay_phase(r,'guess' if phase=='draw' else 'draw',now)
 elif phase=='review':
  chain=r['chains'][r['index']]
  r['results'].append([[sum(ballot[i]==vote for ballot in answers.values()) for vote in (1,-1)]
                       if all(x['value'] for x in chain[2*i:2*i+3]) else [0,0] for i in range(r['steps']//2)])
  r['index']+=1
  if r['index']<n:relay_phase(r,'review',now)
  else:relay_phase(r,'best',now)
 elif phase=='best':
  votes=collections.Counter(v for v in answers.values() if v!='skip')
  r['winners']=[k for k,v in votes.items() if v==max(votes.values())]
  r['votes']=dict(votes)
  relay_record(r)
  relay_phase(r,'done',now)

def relay_submit(r,user,d,now):
 phase=r['phase']
 require(d.get('stamp')==r['stamp'] and user not in r['answers'],'本轮已结束或已提交')
 value=d.get('value')
 if phase=='draw':value=relay_art(value)
 elif phase=='guess':
  require(isinstance(value,str) and value.isprintable() and 1<=len(value.strip())<=32,'猜词需为 1–32 个字符')
  value=value.strip()
 elif phase=='review':
  require(now-r['started']>=3*r['steps'],'请看完本条接龙')
  require(type(value) is list and len(value)==r['steps']//2 and all(type(x) is int and x in (-1,0,1) for x in value),'请逐项投票')
 elif phase=='best':
  eligible={str(c)+'-'+str(i) for c,chain in enumerate(r['chains']) for i in range(1,len(chain),2)
            if chain[i]['value'] and chain[i]['by']!=list(r['people']).index(user)}
  require(value=='skip' or value in eligible,'请选择其他玩家的画作')
 else:raise ValueError('当前不能提交')
 r['answers'][user]=value
 relay_advance(r,now)

def relay_view(code,r,user,d,now):
 people=r['people']
 me=list(people).index(user)
 phase=r['phase']
 host=relay_host(r,now)
 state=dict(code=code,title=r['title'],public=r['public'],phase=phase,me=me,host=host==user,hostIndex=list(people).index(host),
            players=[dict(nick=p['nick'],online=now-p['seen']<15,ready=p['ready']) for p in people.values()])
 if phase=='wait':return state
 state.update(stamp=r['stamp'],step=r['step'],steps=r['steps'],index=r['index'],count=len(r['answers']),
              submitted=user in r['answers'],left=max(0,int(r['deadline']-now+.999)))
 if phase=='review':state['visible']=min(r['steps']+1,1+int((now-r['started'])/3))
 if d.get('known')==r['stamp']:return state
 if phase in ('draw','guess'):
  # Never send the other books or the original word to a guesser.
  state['prompt']=r['chains'][(me-r['step'])%len(people)][-1]['value']
 elif phase=='review':
  state['chain']=r['chains'][r['index']]
 else:
  state.update(chains=r['chains'],results=r['results'])
  if phase=='done':state.update(winners=r['winners'],votes=r['votes'])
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
                         phase='wait',people={},last=now)
 r=relay_rooms.get(code)
 require(r,'接龙房间已失效')
 people=r['people']
 if action in ('create','join') and user not in people:
  require(r['phase']=='wait' and len(people)<RELAY_LIMIT,'游戏已开始或房间已满')
  people[user]=dict(nick=nicknames[user],seen=now,ready=False,invites={})
 require(user in people,'座位已失效')
 people[user]['away']=False
 people[user]['seen']=r['last']=now
 relay_advance(r,now)
 host=relay_host(r,now)==user
 if action=='leave':
  if r['phase']=='wait':del people[user]
  else:people[user].update(seen=now-100,away=True)
  return {}
 if action=='ready':
  require(r['phase']=='wait','游戏已开始')
  people[user]['ready']=d.get('ready') is True
 elif action=='start':
  require(host and r['phase']=='wait' and len(people)>=3,'至少三人，由房主开局')
  require(all(now-p['seen']<15 and (u==user or p['ready']) for u,p in people.items()),'请等待所有玩家上线并准备')
  n=len(people)
  r.update(chains=[[dict(value=w)] for w in sample_words(n)],steps=n+n%2,step=0,index=0,results=[])
  relay_phase(r,'draw',now)
 elif action=='submit':relay_submit(r,user,d,now)
 elif action=='again':
  require(host and r['phase']=='done','请等待房主再开一局')
  for u,p in list(people.items()):
   if now-p['seen']>=15:del people[u]
   else:p['ready']=False
  r.update(phase='wait',chains=[],answers={})
 else:require(action in ('join','create','poll'),'操作无效')
 return relay_view(code,r,user,d,now)
