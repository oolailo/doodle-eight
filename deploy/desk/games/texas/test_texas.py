"""Exercise the packaged game with isolated sessions."""
import json,runpy,sys,tempfile,time,types
from pathlib import Path

def exercise(g,n):
 clients=[]
 for i in range(n+1):
  token=f'{i+1:064x}'
  name='texas'+str(i)
  g['player_sessions'][token]=(name,time.monotonic()+600)
  g['nicknames'][name]='玩家'+str(i)
  clients.append(types.SimpleNamespace(headers={'Cookie':'__Host-player='+token,'Origin':'https://blueme-game.duckdns.org'}))
 play=g['game_modules']['texas']['play']
 created=play(clients[0],dict(a='create',public=True))
 code=created['code']
 room=g['texas_rooms'][code]
 def act(i,a='poll',**kw):
  return play(clients[i],dict(a=a,code=code,stamp=kw.pop('stamp',room['stamp']),**kw))
 def reject(*args,**kw):
  try:act(*args,**kw)
  except ValueError:return
  raise AssertionError(args)
 assert g['texas_lobby']('texas1')[0]['code']==code
 reject(0,'start')
 for i in range(1,n):act(i,'join')
 if n==8:reject(n,'join')
 assert created['rounds']==5
 reject(1,'rounds',value=10)
 for v in (0,3,6,99,101,105,True,'5'):reject(0,'rounds',value=v)
 for v in range(100,0,-5):assert act(0,'rounds',value=v)['rounds']==v
 for i in range(1,n):act(i,'ready')
 s=act(0,'start')
 def actor():return int(room['turn'][5:])
 assert actor()==(0 if n==2 else 3%n)
 assert s['pot']==15 and 'deck' not in s
 for i in range(n):
  view=act(i,'join')
  assert [len(p['cards']) for p in view['players']]==[2 if j==i else 0 for j in range(n)]
 reject((actor()+1)%n,'call')
 reject(actor(),'raise',amount=19)
 reject(actor(),'raise',amount=21)
 reject(actor(),'raise',amount=1001)
 reject(actor(),'check')
 stale=room['stamp']
 act(actor(),'raise',amount=30)
 reject(actor(),'call',stamp=stale)
 for cards in (0,3,4,5):
  if cards:assert actor()==1
  for _ in range(n-int(cards==0)):
   i=actor()
   v=act(i)
   assert len(v['board'])==cards
   s=act(i,'call' if v['call'] else 'check')
 assert s['phase']=='reveal' and s['pot']==n*30
 assert all(p['rank'] and p['cards'] for p in s['players'])
 assert sum(p['stack'] for p in s['players'])==n*1000
 act(0,'next')
 assert room['button']==1
 room['deadline']=0
 s=act(0)
 while s['phase']=='play':s=act(actor(),'fold')
 assert not any(p['rank'] for p in s['players'])
 for hand in (3,4):
  assert act(0,'next')['round']==hand
  while room['phase']=='play':act(actor(),'fold')
  assert room['phase']=='reveal'
 assert act(0,'next')['round']==5
 while room['phase']=='play':
  i=actor()
  v=act(i)
  s=act(i,'raise',amount=v['maximum']) if v['canRaise'] else act(i,'call' if v['call'] else 'check')
 assert s['phase']=='done' and sum(p['stack'] for p in s['players'])==n*1000
 assert act(0,'again')['phase']=='wait'
 del g['texas_rooms'][code]

def test_texas():
 if sys.platform=='win32':sys.modules.setdefault('fcntl',types.ModuleType('fcntl'))
 release=json.loads((Path(__file__).resolve().parents[3]/'release.json').read_text(encoding='utf8'))
 with tempfile.TemporaryDirectory() as folder:
  path=Path(folder)/'game.py'
  path.write_bytes(release['game'].encode())
  path.with_name('index.html').write_bytes(release['html'].encode())
  g=runpy.run_path(str(path))
  assert g['party_page']('/?game=texas')==g['TEXAS_PAGE']
  assert g['texas_rank']([12,0,1,2,3,20,21])==(8,5)
  assert g['texas_rank']([12,25,38,11,24,37,0])==(6,14,13)
  for n in range(2,9):exercise(g,n)
  # An incomplete all-in raise cannot reopen action for a previous caller.
  r=dict(people={i:dict(stack=n,seat=i,nick=str(i)) for i,n in enumerate([100,14,100])},
         rounds=2,round=0)
  g['texas_start'](r,0)
  move=g['texas_move']
  move(r,'call',None,1)
  move(r,'raise',14,2)
  assert r['turn']==2 and g['texas_can_raise'](r,2)
  assert g['texas_min_raise'](r)==25
  move(r,'call',None,3)
  assert r['turn']==0 and not g['texas_can_raise'](r,0)
  move(r,'call',None,4)
  assert len(r['board'])==3 and g['texas_can_raise'](r,2)
  # Three unequal stacks. Aces win the main pot, kings win the side pot.
  ps={i:dict(cards=[12-i,25-i],stack=0,paid=paid,won=0,nick=str(i)) for i,paid in enumerate([20,50,100])}
  r=dict(people=ps,order=list(ps),pots=[],board=[0,15,31,46,9],round=1,rounds=1)
  g['texas_settle'](r,list(ps))
  assert [p['stack'] for p in ps.values()]==[60,60,50]
  r.update(board=[8,9,10,11,12],pots=[])
  for p in ps.values():p.update(stack=0,paid=5,won=0)
  g['texas_settle'](r,[0,1])
  assert [p['stack'] for p in ps.values()]==[7,8,0]
 print('PASS Texas: 2-8 seats, private hands, betting, showdown, timeout, side pots, ties')

if __name__=='__main__':test_texas()
