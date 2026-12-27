import json,sys,tempfile,shutil,runpy,types,re,subprocess
from pathlib import Path
base=Path(__file__).resolve().parent
release=json.loads((base.parent/'release.json').read_text(encoding='utf8'))
def test_player():
 if sys.platform=='win32':sys.modules.setdefault('fcntl',types.ModuleType('fcntl'))
 with tempfile.TemporaryDirectory() as folder:
  root=Path(folder)
  shutil.copy(base/'reviewer.py',root)
  (root/'index.html').write_text(release['html'],encoding='utf8')
  (root/'game.py').write_text(release['game'],encoding='utf8')
  for js in re.findall(r'<script>(.*?)</script>',release['html'],re.S):
   subprocess.run(['node','--check'],input=js.encode(),check=True)
  worker=runpy.run_path(str(root/'reviewer.py'))
  db=worker['db']
  try:
   game=runpy.run_path(str(root/'game.py'))
   account=game['player_account']
   play=game['player_game']
   def dispatch(d,wait=True):
    with db:return worker['request'](d)
   account.__globals__['enqueue']=dispatch
   def browser():
    return types.SimpleNamespace(headers={'Origin':'https://blueme-game.duckdns.org'})
   def login(req,action,name,password='example password'):
    result=account(req,dict(action=action,name=name,password=password))
    req.headers['Cookie']='__Host-player='+req.player_cookie
    return result
   def rejected(fn,*args,**kw):
    try:fn(*args,**kw)
    except ValueError:return
    raise AssertionError('expected rejection')
   a,b=browser(),browser()
   rejected(play,a,dict(a='create'))
   assert login(a,'register','Alice')['name']=='Alice'
   rejected(login,b,'register','alice')
   rejected(login,b,'login','Alice','wrong password')
   assert login(b,'register','Bob')['name']=='Bob'
   room=play(a,dict(a='create',name='fake'))
   assert room['players'][0][0]=='Alice'
   play(b,dict(a='join',code=room['code']))
   poll=dict(a='poll',code=room['code'],key=room['key'])
   rejected(play,b,poll)
   play(a,poll)
   code=room['code']
   watch=dict(a='watch',code=code)
   rejected(play,a,watch)
   viewers=[browser() for _ in range(5)]
   for i,v in enumerate(viewers):login(v,'register','Guest'+str(i))
   first=play(viewers[0],watch)
   spectator=dict(a='poll',code=code,key=first['key'])
   rejected(play,viewers[1],spectator)
   rejected(play,viewers[0],dict(spectator,a='guess'))
   live=game['rooms'][code]
   live.update(phase='play',picture='preview',word='Apple',until=10**12,hint_at=10**12,turn=0,spicy=True,joked=False)
   rejected(play,a,dict(poll,a='bullet',picture='preview',text='A pp le'))
   result=play(a,dict(poll,a='bullet',picture='preview',text='加油！'))
   assert not result['chat'] and result['bullets'][0][2]=='加油！'
   rejected(play,a,dict(poll,a='bullet',picture='preview',text='too soon'))
   play(b,dict(poll,key=list(live['players'])[1],a='phrase',picture='preview',index=0))
   game['quip'](live,'fast')
   visible=play(viewers[0],spectator)
   assert not visible['chat'] and len(visible['bullets'])==3 and visible['bullets'][-1][-1]
   live.update(phase='wait',turn=-1,spicy=False,word='')
   stats=dict(action='stats',name='Alice')
   rejected(account,browser(),stats)
   assert account(a,stats)==dict(games=0,rounds=0,score=0,likes=0)
   import time
   for rounds in [2,1]:
    live['rounds']=rounds
    play(a,dict(poll,a='start'))
    for turn in range(2*rounds):
     live.update(phase='show',until=0,win='ok')
     live['players'][room['key']]['score']+=2
     live['votes']={'one':1 if turn%2==0 else 0,'two':-1}
     game['advance'](live,time.monotonic())
    assert live['phase']=='done'
    payload=game['unsettled'][live['result']['id']]
    dispatch(payload);dispatch(payload)
   assert account(a,stats)==dict(games=2,rounds=3,score=12,likes=3)
   assert account(b,stats)==dict(games=2,rounds=3,score=0,likes=0)
   assert account(viewers[0],stats)['games']==0
   live.update(phase='play',word='hidden',turn=0,lines=[[[0,4,5,6]]])
   for v in viewers[1:4]:
    snap=play(v,watch)
    assert not snap['word'] and snap['lines']==[[0,4,5,6]] and len(snap['players'])==2
   rejected(play,viewers[4],watch)
   live['phase']='show'
   assert play(viewers[0],spectator)['word']=='hidden'
   play(viewers[0],dict(spectator,a='leave'))
   assert play(viewers[4],watch)['watchers'][0]=='Guest4'
   live['watchers'][snap['key']]['seen']-=31
   assert play(viewers[0],watch)['watchers'][3]=='Guest0'
   account(a,dict(action='logout'))
   rejected(play,a,poll)
   assert login(a,'login','alice')['name']=='Alice'
   new=play(a,dict(a='create'))
   code=new['code']
   def move(req,seat,action,**kw):
    return play(req,dict(a=action,code=code,key=seat['key'],**kw))
   join=dict(a='join',code=code)
   bob=play(b,join)
   assert bob['ai_cutoff']==60
   settings=dict(think=5,duration=130,ai_cutoff=30)
   rejected(move,b,bob,'settings',**settings)
   rejected(move,a,new,'settings',**dict(settings,ai_cutoff=-1))
   rejected(move,a,new,'settings',**dict(settings,ai_cutoff=True))
   assert move(a,new,'settings',**settings)['ai_cutoff']==30
   assert move(b,bob,'poll')['ai_cutoff']==30
   guest=play(viewers[0],dict(a='watch',code=code))
   def kick(req,seat,name,target,kind='player'):
    return move(req,seat,'kick',kind=kind,target=target,name=name)
   rejected(kick,b,bob,'Alice',1)
   rejected(kick,a,new,'Alice',1)
   wid=move(a,new,'poll')['watchIds'][0]
   rejected(kick,a,new,'Guest0','stale','watch')
   assert not any(kick(a,new,'Guest0',wid,'watch')['watchers'])
   rejected(move,viewers[0],guest,'poll')
   rejected(play,viewers[0],join)
   third=play(viewers[1],join)
   move(a,new,'start')
   rejected(move,a,new,'settings',**dict(settings,ai_cutoff=0))
   active=game['rooms'][code]
   active.update(phase='show',until=0)
   game['advance'](active,time.monotonic())
   assert active['turn']==1
   after=kick(a,new,'Bob',2)
   assert after['players'][after['turn']][0]=='Guest1'
   rejected(move,b,bob,'poll')
   rejected(play,b,dict(a='watch',code=code))
   assert kick(a,new,'Guest1',3)['phase']=='wait'
   active['removed']['Bob']=0
   play(b,join)
   assert len(kick(a,new,'Bob',4)['players'])==1
   # Simulate an unchanged drawing, 20 recognition requests and a late reply.
   vision=game['process_vision']
   active.update(phase='play',turn=0,local=True,bot=dict(name='AI',solved=0,score=0),
                 category=next(iter(game['banks'])),word='目标',duration=130,until=130,
                 hint_at=150,next_ai=5,last_guess=0,lines=[[[0,4,5,6]]],total=4,
                 attempts=[],seen_guess=None,job=None,spicy=False,wrong=0)
   for tick in range(5,100,5):
    active['last']=tick
    job=vision({},tick,True)['job']
    assert not vision({},tick+1,True)
    vision(dict(job=job,answer=str((tick-5)//10+10)),tick+.1,True)
   assert len(active['attempts'])>5
   active['until']=131
   late=vision({},100,True)['job']
   assert not vision({},101,True)
   vision(dict(job=late,answer='目标'),101,True)
   assert not active['bot']['solved'] and '目标' not in active['attempts']
   assert not vision({},106,True)
   active.update(ai_cutoff=60,until=170,last=110,next_ai=110)
   assert not vision({},110,True)
   active.update(ai_cutoff=0,until=111)
   assert vision({},110,True)['job']
   assert not game['ai_window'](active,111)
   assert game['ADMIN']==(base/'admin.html').read_text(encoding='utf8')
   subprocess.run(['node','--check'],input=game['ADMIN'].split('<script>')[1].split('</script>')[0].encode(),check=True)
   import hashlib
   admin=browser()
   admin.headers['Cookie']='__Host-desk='+'a'*64
   def desk(op,**kw):return game['manage'](admin,dict(op=op,**kw))
   assert desk('list',tab='players')=={'login':True}
   assert desk('account_state',name='Alice',disabled=True)=={'login':True}
   db.execute('insert into devices values(?,null,0,4102444800)',(hashlib.sha256(b'a'*64).hexdigest(),))
   users=desk('list',tab='players',q='ali')
   assert users['total']==1 and set(users['rows'][0])=={'name','disabled','created','last_login','games','rounds','score','likes'}
   all_users={r['name']:r for r in desk('list',tab='players')['rows']}
   for req,name in [(a,'Alice'),(b,'Bob'),(viewers[0],'Guest0')]:
    assert account(req,stats).items()<=all_users[name].items()
   desk('account_state',name='Alice',disabled=True)
   assert desk('list',tab='players',status='停用')['rows'][0]['score']==12
   rejected(play,a,dict(a='create'))
   rejected(login,a,'login','Alice')
   desk('account_state',name='Alice',disabled=False)
   assert login(a,'login','Alice')['name']=='Alice'
   db.executemany('insert into words values(?,?,?,?,0)',[(str(i),'食物','水果','简单') for i in range(14)])
   for i in range(2):dispatch(dict(op='vote',word='1',pic='p',seat=i,tag='好题'))
   vote=dict(w='1',pic='p',seat=0)
   desk('vote_state',closed=True,**vote)
   assert desk('list',tab='feedback',status='未处理',tag='好题',c='食物')['total']==1
   assert desk('list',tab='feedback',status='已处理')['total']==1
   desk('vote_state',closed=False,**vote)
   assert desk('list',tab='words')['rows'][0]['todo']==2
   desk('pause',w='1',pause=True)
   assert desk('list',tab='words',status='停用')['total']==1
   desk('pause',w='1',pause=False)
   print('PASS')
  finally:db.close()

if __name__=='__main__':test_player()
