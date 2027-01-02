"""Exercise the packaged game with isolated sessions."""
import json,runpy,sys,tempfile,time,types
from pathlib import Path

def exercise(g,n):
 clients=[]
 for i in range(n+1):
  token=f'{i+1:064x}'
  name='bluff'+str(i)
  g['player_sessions'][token]=(name,time.monotonic()+600)
  g['nicknames'][name]='玩家'+str(i)
  clients.append(types.SimpleNamespace(headers={'Cookie':'__Host-player='+token,'Origin':'https://blueme-game.duckdns.org'}))
 play=g['game_modules']['bluff']['play']
 created=play(clients[0],dict(a='create',public=True))
 code=created['code']
 room=g['bluff_rooms'][code]
 def act(i,a='poll',**kw):
  return play(clients[i],dict(a=a,code=code,stamp=kw.pop('stamp',room['stamp']),**kw))
 def reject(*args,**kw):
  try:act(*args,**kw)
  except ValueError:return
  raise AssertionError(args)
 assert g['bluff_lobby']('bluff1')[0]['code']==code
 reject(0,'start')
 for i in range(1,n):act(i,'join')
 if n==4:reject(n,'join')
 assert g['bluff_lobby']('bluff1')[0]['capacity']==4
 from unittest.mock import patch
 for i in range(1,n):act(i,'ready')
 with patch.object(g['secrets'],'randbelow',side_effect=[5]+[0]*(n-1)+[1]):
  state=act(0,'start')
 assert state['target']==1 and state['round']==1
 hands=[act(i,'join')['hand'] for i in range(n)]
 assert all(len(h)==5 for h in hands)
 assert all(sum(h.count(c) for h in hands)<=2 for c in range(18))
 assert all('hand' not in p for p in state['players'])
 assert 'pop_at' not in json.dumps(state)
 reject(1,'put',indices=[0])
 reject(0,'challenge')
 for bad in ([],[0,0],[0,1,2,3],[-1],[5],[True],['1']):reject(0,'put',indices=bad)
 ps=room['people']
 def resume():
  room['deadline']=0
  return act(0,'join')
 def challenge(honest):
  u=room['turn']
  i=int(u[5:])
  card=room['target']*4
  k=min(3,len(ps[u]['hand']))
  ps[u]['hand'][:k]=([card,16,17] if honest else [(card+4)%16,16,card])[:k]
  state=act(i,'put',indices=list(range(k)),count=1,target=99)
  j=int(room['turn'][5:])
  assert state['count']==k and not act(j)['shown'] and state['target']==card//4
  reject(i,'accept')
  state=act(j,'challenge')
  assert len(state['shown'])==k
  reject(j,'challenge')
  return state
 # First shot pops for every player except player zero.
 for i in range(n-2):
  state=challenge(room['turn']=='bluff0')
  assert state['penalty']['popped'] and state['penalty']['shots']==1
  assert state['phase']=='reveal'
  resume()
  assert len(room['order'])==n-i-1
  assert not act(i+1)['hand']
  reject(i+1,'put',indices=[0])
 # Pick who must lose without changing the secret slot between hands.
 for shot in range(1,7):
  state=challenge(room['turn']!='bluff0')
  assert state['penalty']['id']==ps['bluff0']['id']
  assert state['penalty']['shots']==shot and state['penalty']['popped']==(shot==6)
  if shot<6:
   assert state['phase']=='reveal'
   v=resume()
   assert v['players'][0]['shots']==shot and ps['bluff0']['pop_at']==6
 assert state['phase']=='done' and [p['place'] for p in state['ranking']]==list(range(1,n+1))
 assert act(0,'again')['phase']=='wait'
 for i in range(1,n):act(i,'ready')
 state=act(0,'start')
 assert all(not p['shots'] and not p['place'] for p in state['players'])
 assert resume()['count']==1
 assert not resume()['count']
 for i in list(range(1,n))+[0]:
  act(i,'put',indices=[0,1,2])
  act((i+1)%n,'accept')
 act(1,'put',indices=[0,1])
 assert act(2%n,'accept')['redeal']
 assert resume()['round']==2
 del g['bluff_rooms'][code]

def test_bluff():
 if sys.platform=='win32':sys.modules.setdefault('fcntl',types.ModuleType('fcntl'))
 release=json.loads((Path(__file__).resolve().parents[3]/'release.json').read_text(encoding='utf8'))
 with tempfile.TemporaryDirectory() as folder:
  path=Path(folder)/'game.py'
  path.write_bytes(release['game'].encode())
  path.with_name('index.html').write_bytes(release['html'].encode())
  g=runpy.run_path(str(path))
  assert g['party_page']('/?game=bluff')==g['BLUFF_PAGE']
  for n in range(2,5):exercise(g,n)
 print('PASS bluff: seats, private deals, six-slot balloons, challenge, jokers, timeout and ranking')

if __name__=='__main__':test_bluff()
