"""Exercise packaged account routing, turn ownership and isolated voice delivery."""
import json,sys,runpy,time,tempfile,types
from pathlib import Path

def exercise(g,n):
 clients=[]
 for i in range(n+1):
  token=f'{i+1:064x}'
  user='user'+str(i)
  g['player_sessions'][token]=(user,time.monotonic()+600)
  g['nicknames'][user]='玩家'+str(i)
  clients.append(types.SimpleNamespace(headers={'Cookie':'__Host-player='+token,'Origin':'https://blueme-game.duckdns.org'}))
 play=g['game_modules']['who']['play']
 code=play(clients[0],dict(a='create',public=True))['code']
 r=g['who_rooms'][code]
 def act(i,a='poll',**kw):
  return play(clients[i],dict(a=a,code=code,**kw))
 def reject(*args,**kw):
  try:act(*args,**kw)
  except ValueError:return
  raise AssertionError(args)
 reject(0,'start')
 act(0,'deck',value='测试1')
 for i in range(1,n):
  act(i,'join')
  act(i,'ready')
 reject(0,'deck',value=[])
 reject(0,'deck',value=['测试1','不存在'])
 reject(1,'deck',value=['测试1','测试2'])
 assert act(0,'deck',value=['测试1'])['players'][1]['ready']
 if n==2:
  state=act(0,'deck',value=['测试1','测试2'])
  assert not state['players'][1]['ready'] and act(1)['selected']==['测试1','测试2']
  assert len(act(0,'deck',value=g['who_decks'])['selected'])==25
  act(0,'deck',value=['测试1'])
  act(1,'ready')
 reject(1,'start')
 reject(1,'deck',value='测试0')
 if n==8:reject(n,'join')
 s=act(0,'start')
 assert s['left']==60 and s['decks'][s['deck']]=='测试1'
 reject(n,'join')
 cards=[p['card'] for p in r['people'].values()]
 assert len(set(cards))==n
 for i in range(n):
  assert [p['card'] for p in act(i)['players']]==[None if j==i else v for j,v in enumerate(cards)]
 exercise_voice(g,clients,code,s)
 assert act(0,'flip',deal=s['deal'],value=cards[0])['flips']==[cards[0]]
 assert act(1)['flips']==[]
 assert act(0,'join')['flips']==[cards[0]]
 reject(0,'guess',stamp=s['stamp'],value=cards[0])
 act(0,'flip',deal=s['deal'],value=cards[0])
 assert act(0,known=s['deal'],flipRev=4,flips=[0,1])['flips']==[0,1]
 assert act(0,known=s['deal'],flipRev=3,flips=[])['flips']==[0,1]
 assert act(1)['flips']==[]
 reject(0,known=s['deal'],flipRev=5,flips=[32])
 assert act(0,known=s['deal'],flipRev=5,flips=[])['flips']==[]
 reject(1,'guess',stamp=s['stamp'],value=cards[1])
 # Passing and timing out preserve the one guess, even across multiple rounds.
 for i in range(n):act(i,'pass',stamp=act(i)['stamp'])
 assert act(0)['round']==2
 reject(0,'guess',stamp=s['stamp'],value=cards[0])
 r['deadline']=time.monotonic()-0.1
 assert act(1)['turn']==s['players'][1]['id']
 for i in range(1,n):act(i,'pass',stamp=act(i)['stamp'])
 assert act(0)['round']==3
 reject(0,'guess',stamp=act(0)['stamp'],value=cards[1])
 reject(1,'choose',stamp=act(0)['stamp'])
 locked=act(0,'choose',stamp=act(0)['stamp'])
 assert act(1)['choosing'] and act(0,'join')['choosing']
 for action in ('pass','choose'):reject(0,action,stamp=locked['stamp'])
 reject(0,'flip',deal=s['deal'],value=0)
 reject(1,'cancel',stamp=locked['stamp'])
 deadline=r['deadline']
 resumed=act(0,'cancel',stamp=locked['stamp'])
 assert not act(1)['choosing'] and not resumed['players'][0]['guessed'] and r['deadline']==deadline
 reject(0,'guess',stamp=locked['stamp'],value=cards[1])
 locked=act(0,'choose',stamp=resumed['stamp'])
 act(0,'guess',stamp=locked['stamp'],value=cards[1])
 assert act(0,'join')['players'][0]['guessed']
 if n>2:
  for i in range(1,n):act(i,'pass',stamp=act(i)['stamp'])
  assert act(1)['round']==4 and act(1)['turn']==s['players'][1]['id']
 reject(0,'guess',stamp=act(0)['stamp'],value=cards[0])
 for i in range(1,n):
  end=act(i,'guess',stamp=act(i,'choose',stamp=act(i)['stamp'])['stamp'],value=cards[i])
 assert end['phase']=='done' and [p['score'] for p in end['players']]==[0]+list(range(n+2,3,-1))
 assert [p['place'] for p in end['ranking']]==list(range(1,n+1))
 assert [p['points'] for p in end['ranking']]==list(range(n+2,3,-1))+[0]
 assert act(1)['ranking']==end['ranking']
 assert 'ranking' not in s
 assert act(0,'again')['phase']=='wait'
 for i in range(1,n):act(i,'ready')
 assert not any(p['guessed'] for p in act(0,'start')['players'])
 for i in range(n):
  wrong=(r['people']['user'+str(i)]['card']+1)%32
  end=act(i,'guess',stamp=act(i,'choose',stamp=act(i)['stamp'])['stamp'],value=wrong)
 assert end['phase']=='done' and all(p['guessed'] and not p['solved'] for p in end['players'])
 assert all(p['place']==1 and p['points']==0 for p in end['ranking'])
 assert sum(p['score'] for p in end['ranking'])==sum(range(4,n+3))
 # Start fresh after a mixed round and an all-wrong round.
 act(0,'again')
 for i in range(1,n):act(i,'ready')
 state=act(0,'start')
 for i in range(n):
  pick=act(i,'choose',stamp=state['stamp'])
  state=act(i,'guess',stamp=pick['stamp'],value=r['people']['user'+str(i)]['card'])
  if i<n-1:assert f'+{n-i+2} 分' in state['notice']
 assert [p['points'] for p in state['ranking']]==list(range(n+2,2,-1))
 assert sum(p['score'] for p in state['ranking'])==n*(n+1)-1+2*(2*n-1)
 if n==2:
  for target,bonus in [(4,2),(5,1),(8,1),(9,0)]:
   act(0,'again')
   act(1,'ready')
   state=act(0,'start')
   for _ in range(target-1):
    for i in (0,1):state=act(i,'pass',stamp=state['stamp'])
   assert state['round']==target
   for i in (0,1):
    pick=act(i,'choose',stamp=state['stamp'])
    state=act(i,'guess',stamp=pick['stamp'],value=r['people']['user'+str(i)]['card'])
   assert [p['points'] for p in state['ranking']]==[2+bonus,1+bonus]
 for name,size in [('测试2',10),('测试3',32),('测试4',32),('测试5',32),('测试6',32),('测试7',32),('测试8',32),('测试9',32)]:
  act(0,'again')
  act(0,'deck',value=name)
  for i in range(1,n):act(i,'ready')
  s=act(0,'start')
  assert len(set(s['board']))==size and s['board']==act(1)['board']
  assert len({w for w,i in s['board']})==size
  assert 'board' not in act(1,known=s['deal'])
  assert all(0<=p['card']<size for p in r['people'].values())
  reject(0,'flip',deal=s['deal'],value=size)
  reject(0,'guess',stamp=s['stamp'],value=size)
  result=act(0,'end',stamp=s['stamp'])
  assert result['board']==s['board'] and all(not p['guessed'] for p in result['ranking'])
 act(0,'again')
 for i in range(1,n):act(i,'ready')
 started=act(0,'start')
 act(0,'choose',stamp=started['stamp'])
 r['deadline']=time.monotonic()-1
 timed=act(1)
 assert not timed['players'][0]['guessed'] and not timed['choosing']
 result=act(0,'end',stamp=timed['stamp'])
 for skip in (True,False):
  act(0,'again')
  for i in range(1,n):act(i,'ready')
  state=act(0,'start')
  assert not state['finalTurn']
  for i in range(n-1):
   state=act(i,'guess',stamp=act(i,'choose',stamp=state['stamp'])['stamp'],value=0)
  assert state['finalTurn'] and state['left']==60 and state['turn']==state['players'][-1]['id']
  deadline=r['deadline']
  last=act(n-1,'choose',stamp=state['stamp'])
  assert act(n-1,'join')['finalTurn'] and r['deadline']==deadline
  if skip:
   resumed=act(n-1,'cancel',stamp=last['stamp'])
   result=act(n-1,'pass',stamp=resumed['stamp'])
  else:
   r['deadline']=time.monotonic()-1
   result=act(0)
  assert result['phase']=='done' and not result['players'][-1]['guessed']
  assert sum(not p['guessed'] for p in result['ranking'])==1
 act(1,'leave')
 assert act(0)['ranking']==result['ranking']
 del g['who_rooms'][code]

def exercise_voice(g,clients,code,s):
 from unittest.mock import Mock
 voice=g['voice']
 ns=voice.__globals__
 original=ns['readframe']
 peers=g['voice_peers']
 target=Mock(spoke=0)
 outside=Mock(spoke=0)
 peers['who:'+code,s['players'][1]['id']]=target
 peers[code,'other']=outside
 try:
  for i in [-1,0]:
   req=Mock(headers=dict(clients[i].headers,Upgrade='websocket',**{'Sec-WebSocket-Key':'A'*22+'==','Sec-WebSocket-Version':'13'}))
   hello=json.dumps(dict(game='who',code=code,key=s['me'])).encode()
   ns['readframe']=Mock(side_effect=[(129,hello),(130,bytes(640)),(136,b'')])
   voice(req)
   if i<0:target.send.assert_not_called()
  target.send.assert_called_once_with(bytes(641))
  outside.send.assert_not_called()
 finally:
  ns['readframe']=original
  peers.clear()

def exercise_catalog(g):
 names=[f'测试{i}' for i in range(25)]
 rows=[(n,f'模拟{i}号{j}','🌈') for i,n in enumerate(names) for j in range(10 if i==2 else 230 if i==0 else 120)]
 chunk=g['who_chunk']
 chunk(dict(rev=1,index=0,last=False,rows=rows[:150]))
 assert not g['who_decks']
 chunk(dict(rev=1,index=1,last=True,rows=rows[150:]))
 assert len(g['who_decks'])==25 and sum(g['who_sizes'].values())==3000
 import random
 mixed=g['who_deal'](['测试2','测试1'],random.Random(1))
 assert len(mixed)==32 and {name[:3] for name,img in mixed}=={'模拟2','模拟1'}
 print('PASS database catalogue, 3000 cards and atomic sync')

def test_game():
 if sys.platform=='win32':sys.modules.setdefault('fcntl',types.ModuleType('fcntl'))
 release=json.loads((Path(__file__).resolve().parents[3]/'release.json').read_text(encoding='utf8'))
 with tempfile.TemporaryDirectory() as folder:
  path=Path(folder)/'game.py'
  path.write_bytes(release['game'].encode())
  path.with_name('index.html').write_bytes(release['html'].encode())
  g=runpy.run_path(str(path))
  exercise_catalog(g)
  for n in range(2,9):exercise(g,n)
 print('PASS 2-8 players, turns, hidden cards and voice routing')

if __name__=='__main__':test_game()
