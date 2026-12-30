import json,sys,tempfile,shutil,runpy,types,re,subprocess
from pathlib import Path
base=Path(__file__).resolve().parent
release=json.loads((base.parent/'release.json').read_text(encoding='utf8'))
def test_player():
 if sys.platform=='win32':sys.modules.setdefault('fcntl',types.ModuleType('fcntl'))
 with tempfile.TemporaryDirectory() as folder:
  root=Path(folder)
  shutil.copy(base/'reviewer.py',root)
  (root/'index.html').write_bytes(release['html'].encode())
  (root/'game.py').write_text(release['game'],encoding='utf8')
  for js in re.findall(r'<script>(.*?)</script>',release['html'],re.S):
   subprocess.run(['node','--check'],input=js.encode(),check=True)
  import sqlite3
  legacy=sqlite3.connect(root/'reviews.db')
  legacy.executescript("""create table match_stats(name text collate nocase,match_id text,rounds integer,score integer,likes integer,primary key(name,match_id));
  insert into match_stats values('OldUser','old',2,13,4);
  create table players(name text primary key collate nocase,salt blob,verifier blob);
  insert into players values('OldUser',x'00',x'00');""")
  legacy.close()
  worker=runpy.run_path(str(root/'reviewer.py'))
  db=worker['db']
  try:
   game=runpy.run_path(str(root/'game.py'))
   from test_bank import sample_rows
   game['load_bank'](sample_rows())
   route=game['party_page']
   home=route('/')
   assert set(game['game_modules'])=={x['id'] for x in json.loads((base/'party/games.json').read_text(encoding='utf8'))}
   assert route('/?game=draw')==route('/?v=desk22')==release['html'].encode()
   assert route('/?game=unknown')==home and len(home)<len(game['page'])/2
   assert all(marker not in home for marker in (b'new WebSocket',b'<canvas',b'function pump(',b"action:'lobby'",b'function openLobby'))
   assert b'function showFriends()' in home and b'playerPanel(chooseGame)' in home
   subprocess.run(['node',str(base/'test_party.cjs')],input=home,check=True)
   print('Home bytes:',len(home),'Draw bytes:',len(game['page']))
   account=game['player_account']
   play=game['player_game']
   def dispatch(d,wait=True):
    with db:return worker['request'](d)
   account.__globals__['enqueue']=dispatch
   awards=dict(players={i:dict(name=str(i),likes=0,solved=0) for i in range(6)},best=None,cycle=1)
   def save_art(i,likes,word):
    awards.update(turn=i,picture=word,word=word,votes=dict.fromkeys(range(likes),1),lines=[[[0,4,i,likes]]])
    game['save_picture'](awards)
   for i in range(6):
    save_art(i,2,'art'+str(i))
    save_art(i,2,'duplicate'+str(i))
   assert [w['word'] for w in awards['best']['works']]==['art'+str(i) for i in range(5)]
   assert [lines[0][2] for lines in awards['art']]==list(range(5))
   save_art(5,3,'new winner')
   save_art(4,2,'lower')
   assert len(awards['art'])==1 and awards['best']['works'][0]['word']=='new winner'
   def browser():
    return types.SimpleNamespace(headers={'Origin':'https://blueme-game.duckdns.org'})
   assert db.execute("select nickname from players where name='OldUser'").fetchone()[0]=='OldUser'
   assert worker['player_stats']('OldUser')==dict(games=1,rounds=2,score=13,likes=4,hits=0,draw_hits=0)
   def login(req,action,name,password='example password',**kw):
    result=account(req,dict(action=action,name=name,password=password,**kw))
    req.headers['Cookie']='__Host-player='+req.player_cookie
    return result
   def rejected(fn,*args,**kw):
    try:fn(*args,**kw)
    except ValueError:return
    raise AssertionError('expected rejection')
   a,b=browser(),browser()
   rejected(play,a,dict(a='create'))
   assert login(a,'register','Alice',nickname='小画家')['nickname']=='小画家'
   rejected(account,browser(),dict(action='rename',nickname='小画家'))
   rejected(account,a,dict(action='rename',nickname=' '))
   rejected(account,a,dict(action='rename',nickname='olduser'))
   rejected(login,b,'register','alice')
   rejected(login,b,'login','Alice','wrong password')
   assert login(b,'register','Bob')['name']=='Bob'
   game['player_sessions'].clear()
   assert account(a,dict(action='status'))['nickname']=='小画家'
   assert account(b,dict(action='status'))['name']=='Bob'
   room=play(a,dict(a='create',name='fake'))
   assert room['title']=='小画家的房间'
   assert room['players'][0][0]=='小画家' and 'Alice' not in json.dumps(room)
   joined=play(b,dict(a='join',code=room['code']))
   guest_poll=dict(code=room['code'],key=joined['key'])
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
   def add_member(req,seat,kind,target,nickname):
    return account(req,dict(action='friends',cmd='addMember',code=code,key=seat['key'],
                            kind=kind,target=target,nickname=nickname,peer='OldUser'))
   wid=first['watchIds'][first['watchMe']]
   rejected(add_member,b,room,'watch',wid,'Guest0')
   rejected(add_member,a,room,'player',room['players'][0][4],'小画家')
   rejected(add_member,a,room,'watch','stale','Guest0')
   rejected(add_member,a,room,'watch',wid,'Guest1')
   account(viewers[0],dict(action='rename',nickname='新昵称'))
   row=add_member(a,room,'watch',wid,'Guest0')['friends'][0]
   assert row['nickname']=='新昵称' and not row['accepted'] and 'name' not in row
   rejected(add_member,a,room,'watch',wid,'Guest0')
   account(a,dict(action='friends',cmd='remove',id=row['id']))
   account(viewers[0],dict(action='rename',nickname='Guest0'))
   row=add_member(viewers[0],first,'player',first['players'][0][2],'小画家')['friends'][0]
   assert row['nickname']=='小画家'
   account(a,dict(action='friends',cmd='accept',id=row['id']))
   rejected(add_member,a,room,'watch',wid,'Guest0')
   account(a,dict(action='friends',cmd='remove',id=row['id']))
   rejected(play,viewers[1],spectator)
   rejected(play,viewers[0],dict(spectator,a='guess'))
   live=game['rooms'][code]
   live.update(phase='play',picture='preview',word='Apple',until=10**12,hint_at=10**12,turn=0,spicy=True,joked=False)
   rejected(play,a,dict(poll,a='bullet',picture='preview',text='A pp le'))
   rejected(play,a,dict(poll,a='bullet',picture='preview',text='加油！'))
   result=play(a,dict(poll,a='phrase',picture='preview',index=1,text='忽略自定义文本'))
   assert not result['chat'] and result['bullets'][0][2]==game['phrases'][1]
   rejected(play,a,dict(poll,a='bullet',picture='preview',text='too soon'))
   play(b,dict(poll,key=list(live['players'])[1],a='phrase',picture='preview',index=0))
   game['quip'](live,'fast')
   visible=play(viewers[0],spectator)
   assert not visible['chat'] and len(visible['bullets'])==3 and visible['bullets'][-1][-1]
   live.update(phase='wait',turn=-1,spicy=False,word='')
   stats=dict(action='stats',name='Alice')
   rejected(account,browser(),stats)
   assert account(a,stats)==dict(games=0,rounds=0,score=0,likes=0,hits=0,draw_hits=0)
   import time
   for rounds in [2,1]:
    live['rounds']=rounds
    rejected(play,a,dict(poll,a='start'))
    play(b,dict(guest_poll,a='ready',value=True))
    play(a,dict(poll,a='start'))
    for turn in range(2*rounds):
     if turn%2:game['guess'](live,live['players'][room['key']],live['word'],time.monotonic())
     live.update(phase='show',until=0)
     live['votes']={'one':1 if turn%2==0 else 0,'two':-1}
     game['advance'](live,time.monotonic())
    assert live['phase']=='done'
    payload=game['unsettled'][live['result']['id']]
    dispatch(payload);dispatch(payload)
   assert account(a,stats)==dict(games=2,rounds=3,score=6,likes=3,hits=3,draw_hits=0)
   assert account(b,stats)==dict(games=2,rounds=3,score=6,likes=0,hits=0,draw_hits=3)
   assert account(viewers[0],stats)['games']==0
   live.update(phase='play',word='hidden',turn=0,lines=[[[0,4,5,6]]])
   for v in viewers[1:4]:
    snap=play(v,watch)
    assert not snap['word'] and snap['lines']==[[0,4,5,6]] and len(snap['players'])==2
   rejected(play,viewers[4],watch)
   live['phase']='show'
   assert play(viewers[0],spectator)['word']=='hidden'
   play(viewers[0],dict(spectator,a='leave'))
   rejected(add_member,a,room,'watch',wid,'Guest0')
   assert play(viewers[4],watch)['watchers'][0]=='Guest4'
   live['watchers'][snap['key']]['seen']-=31
   assert play(viewers[0],watch)['watchers'][3]=='Guest0'
   account(a,dict(action='logout'))
   assert not account(a,dict(action='status'))['name']
   rejected(play,a,poll)
   assert login(a,'login','alice')['nickname']=='小画家'
   assert account(a,dict(action='rename',name='Bob',nickname='Alice'))['name']=='Alice'
   assert account(a,stats)['score']==6
   assert account(b,dict(action='status'))['nickname']=='Bob'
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
   def public():
    return {x['code']:x for x in account(viewers[2],dict(action='lobby'))['public']}
   assert not public()[code]['playing']
   rejected(move,b,bob,'room_title',title='越权')
   rejected(move,a,new,'room_title',title='  ')
   rejected(move,a,new,'room_title',title='画'*21)
   move(a,new,'room_title',title='  周末画室  ')
   assert public()[code]['title']=='周末画室' and public()[code]['host']=='Alice'
   rejected(move,b,bob,'visibility',public=False)
   move(a,new,'visibility',public=False)
   assert code not in public()
   def friends(req,cmd='list',**kwargs):
    return account(req,dict(action='friends',cmd=cmd,**kwargs))['friends']
   visitor=viewers[2]
   def private():
    return account(visitor,dict(action='lobby',type='private',friends=['Alice']))['private']
   assert not private()
   rejected(friends,browser())
   rejected(friends,a,'add',nickname='Alice')
   outgoing=friends(a,'add',nickname='Guest2')[0]
   fid=outgoing['id']
   assert not outgoing['accepted'] and not outgoing['incoming'] and 'rooms' not in outgoing
   rejected(friends,a,'accept',id=fid)
   rejected(friends,b,'accept',id=fid)
   rejected(friends,visitor,'add',nickname='Alice')
   assert friends(visitor)[0]['incoming'] and 'rooms' not in friends(visitor)[0]
   assert not private()
   assert friends(visitor,'accept',id=fid)[0]['accepted']
   relay=game['game_modules']['relay']['play']
   book=relay(a,dict(a='create',public=False))
   relay_list=dict(action='lobby',game='relay',type='private')
   assert account(visitor,relay_list)['private'][0]['code']==book['code']
   assert account(b,relay_list)['private']==[]
   friends(a,'invite',game='relay',code=book['code'],id=fid)
   invite=next(x for x in friends(visitor)[0]['rooms'] if x['game']=='relay')
   assert invite['invited'] and invite['code']==book['code']
   assert any(x['game']=='relay' and x['code']==book['code'] for x in account(a,dict(action='status'))['rooms'])
   relay(visitor,dict(a='join',code=book['code']))
   relay(visitor,dict(a='leave',code=book['code']))
   relay(a,dict(a='leave',code=book['code']))
   assert len(private())==1 and private()[0]['code']==code and private()[0]['friends']==['Alice']
   assert code not in public()
   second_id=friends(b,'add',nickname='Guest2')[0]['id']
   friends(visitor,'accept',id=second_id)
   assert len(private())==1 and set(private()[0]['friends'])=={'Alice','Bob'}
   friends(visitor,'remove',id=second_id)
   assert friends(a)[0]['online'] and not friends(b)
   rejected(friends,a,'invite',id=fid,code=code,key=bob['key'])
   friends(a,'invite',id=fid,code=code,key=new['key'])
   assert account(visitor,dict(action='friends',atHome=True,badgeOnly=True))=={'count':1}
   listing=friends(visitor)[0]
   assert 'name' not in listing
   entry=next(x for x in listing['rooms'] if x['code']==code)
   assert entry['game']=='draw' and entry['gameName']=='你画我猜'
   assert entry['private'] and entry['invited'] and entry['title']=='周末画室'
   seat=play(visitor,dict(a='join',code=entry['code']))
   move(visitor,seat,'leave')
   rejected(friends,b,'remove',id=fid)
   assert friends(a,'remove',id=fid)==[] and not friends(visitor)
   assert not private()
   rejected(friends,a,'invite',id=fid,code=code,key=new['key'])
   move(a,new,'visibility',public=True)
   rejected(move,a,new,'ready',value=True)
   move(b,bob,'ready',value=True)
   assert public()[code]['ready']==1
   move(b,bob,'ready',value=False)
   move(viewers[1],third,'ready',value=True)
   rejected(move,a,new,'start')
   move(b,bob,'ready',value=True)
   move(a,new,'start')
   assert public()[code]['playing']
   rejected(move,b,bob,'ready',value=True)
   rejected(move,a,new,'visibility',public=False)
   rejected(move,a,new,'settings',**dict(settings,ai_cutoff=0))
   active=game['rooms'][code]
   active.update(phase='show',until=0)
   game['advance'](active,time.monotonic())
   assert active['turn']==1
   trio=list(active['players'].values())
   for guesser in (trio[0],trio[2]):
    game['guess'](active,guesser,active['word'],time.monotonic())
   assert trio[1]['draw_hits']==1 and trio[1]['score']==3 and active['all_bonus']==1
   assert trio[0]['hits']==trio[2]['hits']==1
   for count in range(2,13):
    seats=[dict(name=str(i),solved=0,score=0,guessPoints=0,hits=0,draw_hits=0) for i in range(count)]
    trial=dict(active,players=dict(enumerate(seats)),turn=0,phase='play',win='',all_bonus=0,spicy=False,
               bot=None,word='苹果',chat=[],until=100,began=0)
    for rank,u in enumerate(seats[1:]):
     game['guess'](trial,u,'苹果',1)
     assert u['score']==count-rank
     if rank<count-2:assert seats[0]['score']==rank+1 and not trial['all_bonus']
    assert seats[0]['score']==count-1+count//2 and seats[0]['draw_hits']==1
    assert seats[0]['guessPoints']==0 and trial['phase']=='show'
   for ai_first in (True,False):
    bot=dict(name='AI',score=0,solved=0)
    for u in seats[:2]:u.update(score=0,solved=0)
    trial.update(players=dict(enumerate(seats[:2])),bot=bot,phase='play',win='',all_bonus=0,until=100,ai_cutoff=0)
    for u in ([bot,seats[1]] if ai_first else [seats[1],bot]):
     game['guess'](trial,u,'苹果',1)
     assert trial['all_bonus']==int(bool(seats[1]['solved']))
    assert seats[0]['score']==3
   after=kick(a,new,'Bob',2)
   account(b,dict(action='rename',nickname='蓝鲸'))
   rejected(play,b,join)
   assert after['players'][after['turn']][0]=='Guest1'
   rejected(move,b,bob,'poll')
   rejected(play,b,dict(a='watch',code=code))
   assert kick(a,new,'Guest1',3)['phase']=='wait'
   active['removed']['Bob']=0
   returned=play(b,join)['players'][1]
   assert returned[0]=='蓝鲸'
   assert len(kick(a,new,'蓝鲸',returned[4])['players'])==1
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
   assert desk('who_admin',action='list')=={'login':True}
   assert desk('categories')=={'login':True}
   assert desk('category_state',game='relay',c='成语',enabled=False)=={'login':True}
   assert desk('account_state',name='Alice',disabled=True)=={'login':True}
   reset=dict(name='ResetMe',newPassword='admin chosen password',confirmPassword='admin chosen password')
   assert desk('account_password',**reset)=={'login':True}
   db.execute('insert into devices values(?,null,0,4102444800)',(hashlib.sha256(b'a'*64).hexdigest(),))
   request=worker['request'].__globals__
   request['cats']=['成语','食物']
   def card(action,**kw):
    return desk('who_admin',action=action,**kw)
   rev=card('list')['rev']
   assert card('group',title='测试身份',rev=rev)['ok']
   info=card('list')
   gid=info['groups'][0]['id']
   sample=dict(gid=gid,name='测试图牌',image='⭐')
   rejected(desk,'who_admin',action='import',rev=info['rev'],items=[sample,sample])
   assert card('list')['total']==0
   assert card('import',rev=info['rev'],items=[sample])['ok']
   info=card('list')
   k=info['rows'][0]['id']
   rejected(desk,'who_admin',action='drop_group',id=gid,rev=info['rev'])
   rejected(desk,'who_admin',action='save',id=k,gid=gid,name='换图',image='<script>',rev=info['rev'])
   rev=card('save',id=k,name='换图',gid=gid,enabled=False,image='✨',rev=info['rev'])['rev']
   assert card('list',status='停用')['rows'][0]['image']=='✨'
   rejected(desk,'who_admin',action='delete',id=k,rev=info['rev'])
   rev=card('delete',id=k,rev=rev)['rev']
   assert card('drop_group',id=gid,rev=rev)['ok']
   assert desk('category_add',c='测试分类')['ok']
   rejected(desk,'category_add',c='测试分类')
   rejected(desk,'category_state',game='relay',c='测试分类',enabled=False)
   db.executemany('insert into words(w,c,h,t) values(?,?,?,?)',[('试题甲','成语','寓言','普通'),('试题乙','食物','水果','简单')])
   assert desk('category_state',game='relay',c='成语',enabled=False)['ok']
   rejected(desk,'category_state',game='relay',c='食物',enabled=False)
   assert desk('categories')['rows'][0]['disabled']==['relay']
   game['sync_categories']({'category_off':worker['disabled_categories']()})
   assert '成语' in game['draw_categories']()
   assert set(game['sample_words'](100)).isdisjoint(game['banks']['成语'])
   desk('category_state',game='relay',c='成语',enabled=True)
   desk('category_state',game='draw',c='成语',enabled=False)
   game['sync_categories']({'category_off':worker['disabled_categories']()})
   assert '成语' not in game['draw_categories']()
   assert desk('categories')['rows'][0]['disabled']==['draw']
   desk('category_state',game='draw',c='成语',enabled=True)
   game['sync_categories']({})
   db.execute("delete from words where w in ('试题甲','试题乙')")
   draw_before=desk('list',tab='draw_stats',q='Alice')
   assert draw_before['rows'][0]['score']==6
   assert desk('list',tab='relay_stats')['total']==0
   relay_record=dict(op='relay_result',id='relay01',ts=123,players=[['Alice',2,2,1,3,1,2,1],['Bob',2,2,2,4,1,1,0]])
   dispatch(relay_record);dispatch(relay_record)
   assert desk('list',tab='draw_stats',q='Alice')==draw_before
   assert desk('list',tab='relay_stats',q='Alice')['rows'][0]['best']==1
   assert desk('list',tab='relay_matches',q='relay01')['total']==2
   assert desk('list',tab='draw_matches',q='relay01')['total']==0
   assert desk('list',tab='relay_stats')['summary']==[1,2,4,4,3,7,2,3,1]
   users=desk('list',tab='players',q='ali')
   assert desk('list',tab='players',q='蓝鲸')['rows'][0]['name']=='Bob'
   assert users['total']==1 and set(users['rows'][0])=={'name','nickname','disabled','created','last_login','games','rounds','score','likes','hits','draw_hits'}
   all_users={r['name']:r for r in desk('list',tab='players')['rows']}
   for req,name in [(a,'Alice'),(b,'Bob'),(viewers[0],'Guest0')]:
    assert account(req,stats).items()<=all_users[name].items()
   desk('account_state',name='Alice',disabled=True)
   assert desk('list',tab='players',status='停用')['rows'][0]['score']==6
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
   # Different signed-in devices. Only an explicit takeover rotates the seat.
   first,second,other=browser(),browser(),browser()
   login(first,'register','Phone',nickname='小星星')
   login(other,'register','Teammate')
   old=play(first,dict(a='create',public=False))
   code=old['code']
   assert code not in public()
   teammate=play(other,dict(a='join',code=code))
   move(other,teammate,'ready',value=True)
   move(first,old,'start')
   playing=game['rooms'][code]
   playing.update(phase='play',until=time.monotonic()+60,hint_at=time.monotonic()+40,
                  lines=[[[0,4,20,20]]],total=4)
   playing['players'][old['key']]['score']=17
   playing['players'][old['key']]['seen']-=100
   available=login(second,'login','Phone')['rooms']
   assert len(available)==1 and available[0]['score']==17 and 'key' not in available[0]
   take=dict(a='resume',code=code,ticket=available[0]['ticket'])
   rejected(play,other,take)
   recovered=play(second,take)
   assert recovered['key']!=old['key'] and recovered['host']
   assert recovered['turn']==recovered['me']==0 and recovered['word']==playing['word']
   assert recovered['lines']==[[0,4,20,20]] and recovered['players'][0][1]==17
   rejected(move,first,old,'poll')
   rejected(play,first,take)
   assert move(other,teammate,'poll')['word']==''
   watch1,watch2=browser(),browser()
   login(watch1,'register','Observer')
   watching=play(watch1,dict(a='watch',code=code))
   card=login(watch2,'login','Observer')['rooms'][0]
   assert card['watching']
   resumed=play(watch2,dict(a='resume',code=code,ticket=card['ticket']))
   assert resumed['watching'] and resumed['word']==''
   rejected(move,watch1,watching,'poll')
   move(watch2,resumed,'leave')
   assert not account(watch2,dict(action='status'))['rooms']
   kick(second,recovered,'Teammate',2)
   assert not account(other,dict(action='status'))['rooms']
   playing['players'][recovered['key']]['seen']-=91
   assert not account(second,dict(action='status'))['rooms']
   # Two sessions for Observer. A client-supplied account name must be ignored.
   change=dict(action='password',name='Alice',password='example password',
               newPassword='new example password',confirmPassword='new example password')
   rejected(account,browser(),change)
   rejected(account,watch2,dict(change,confirmPassword='different'))
   rejected(account,watch2,dict(change,newPassword='short',confirmPassword='short'))
   rejected(account,watch2,dict(change,password='wrong password'))
   assert account(watch1,dict(action='status'))['name']=='Observer'
   original=browser()
   original.headers.update(watch2.headers)
   own=play(watch2,dict(a='create',public=False))
   assert account(watch2,change)=={'ok':True}
   watch2.headers['Cookie']='__Host-player='+watch2.player_cookie
   assert watch2.headers['Cookie']!=original.headers['Cookie']
   assert play(watch2,dict(a='poll',code=own['code'],key=own['key']))['host']
   assert not account(watch1,dict(action='status'))['name']
   assert not account(original,dict(action='status'))['name']
   assert account(a,dict(action='status'))['name']=='Alice'
   game['player_sessions'].clear()
   assert account(watch2,dict(action='status'))['name']=='Observer'
   assert not account(watch1,dict(action='status'))['name']
   rejected(login,browser(),'login','Observer')
   assert login(browser(),'login','Observer',password=change['newPassword'])['name']=='Observer'
   left,right=browser(),browser()
   login(left,'register','ResetMe')
   login(right,'login','ResetMe')
   rejected(account,left,dict(action='account_password',**reset))
   rejected(desk,'account_password',**dict(reset,confirmPassword='wrong confirmation'))
   rejected(desk,'account_password',**dict(reset,newPassword='short',confirmPassword='short'))
   assert account(left,dict(action='status'))['name']=='ResetMe'
   assert desk('account_password',**reset)=={'ok':True,'name':'ResetMe'}
   for client in (left,right):
    assert not account(client,dict(action='status'))['name']
   assert account(watch2,dict(action='status'))['name']=='Observer'
   rejected(login,browser(),'login','ResetMe')
   assert login(left,'login','ResetMe',reset['newPassword'])['name']=='ResetMe'
   assert db.execute("select word from log where action='重置玩家密码'").fetchone()[0]=='ResetMe'
   desk('account_state',name='ResetMe',disabled=True)
   desk('account_password',**reset)
   rejected(login,browser(),'login','ResetMe',reset['newPassword'])
   print('PASS')
  finally:db.close()

if __name__=='__main__':test_player()
