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
   def dispatch(d):
    with db:return worker['request'](d)
   account.__globals__['enqueue']=dispatch
   def browser():
    return types.SimpleNamespace(headers={'Origin':'https://blueme-game.duckdns.org'})
   def login(req,action,name,password='example password'):
    result=account(req,dict(action=action,name=name,password=password))
    req.headers['Cookie']='__Host-player='+req.player_cookie
    return result
   def rejected(fn,*args):
    try:fn(*args)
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
   assert users['total']==1 and set(users['rows'][0])=={'name','disabled','created','last_login'}
   desk('account_state',name='Alice',disabled=True)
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
