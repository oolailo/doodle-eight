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
 act(0,'deck',value='美食')
 for i in range(1,n):
  act(i,'join')
  act(i,'ready')
 reject(1,'start')
 reject(1,'deck',value='动物')
 if n==8:reject(n,'join')
 s=act(0,'start')
 assert s['left']==60 and s['deck']==1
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
 reject(1,'guess',stamp=s['stamp'],value=cards[1])
 # Passing and timing out preserve the one guess, even across multiple rounds.
 for i in range(n):act(i,'pass',stamp=act(i)['stamp'])
 assert act(0)['round']==2
 reject(0,'guess',stamp=s['stamp'],value=cards[0])
 r['deadline']=time.monotonic()-0.1
 assert act(1)['turn']==s['players'][1]['id']
 for i in range(1,n):act(i,'pass',stamp=act(i)['stamp'])
 assert act(0)['round']==3
 act(0,'guess',stamp=act(0)['stamp'],value=cards[1])
 assert act(0,'join')['players'][0]['guessed']
 for i in range(1,n):act(i,'pass',stamp=act(i)['stamp'])
 assert act(1)['round']==4 and act(1)['turn']==s['players'][1]['id']
 reject(0,'guess',stamp=act(0)['stamp'],value=cards[0])
 for i in range(1,n):
  end=act(i,'guess',stamp=act(i)['stamp'],value=cards[i])
 assert end['phase']=='done' and [p['score'] for p in end['players']]==[0]+[n]*(n-1)
 assert act(0,'again')['phase']=='wait'
 for i in range(1,n):act(i,'ready')
 assert not any(p['guessed'] for p in act(0,'start')['players'])
 for i in range(n):
  wrong=(r['people']['user'+str(i)]['card']+1)%32
  end=act(i,'guess',stamp=act(i)['stamp'],value=wrong)
 assert end['phase']=='done' and all(p['guessed'] and not p['solved'] for p in end['players'])
 for name,size in [('数字',10),('动漫冒险',32),('家居百宝',32),('运动',32),('经典人物',32),('天空太空',32),('游乐设施',32),('交通工具',32)]:
  act(0,'again')
  act(0,'deck',value=name)
  for i in range(1,n):act(i,'ready')
  s=act(0,'start')
  assert len(set(s['layout']))==size and s['layout']==act(1)['layout']
  assert max(s['layout'])<g['who_sizes'][name]
  assert all(0<=p['card']<size for p in r['people'].values())
  reject(0,'flip',deal=s['deal'],value=size)
  reject(0,'guess',stamp=s['stamp'],value=size)
  assert act(0,'end',stamp=s['stamp'])['layout']==s['layout']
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
 # Use synthetic records, never export production cards to test fixtures.
 labels=[tags.split()[0][:-1] for _,tags in g['WHO_GROUPS'].values()]
 rows=[('样%02d%03d'%(i,j),'测试',h,j%3) for i,h in enumerate(labels) for j in range(300)]
 rows.append(('宇航员','测试','公共服务',0))
 g['load_bank'](rows)
 def names():
  return [w for deck in g['WHO_NAMES'] for w in deck]+[w for deck in g['who_extra'].values() for w,_ in deck]
 assert len(set(names()))==len(names())==sum(g['who_sizes'].values())==3000
 assert len(g['who_decks'])==25
 import random
 layout,extra=g['who_deal']('职业',random.Random(42))
 assert len(set(layout))==len(extra)==32
 picked=extra[layout[0]][0]
 g['load_bank'](rows,[picked])
 assert picked not in names() and len(names())==3000
 assert extra[layout[0]][0]==picked
 g['load_bank'](list(reversed(rows)))
 assert picked in names()
 print('PASS 3000 unique cards, 25 decks, paused replacements and active deal')

def test_game():
 if sys.platform=='win32':sys.modules.setdefault('fcntl',types.ModuleType('fcntl'))
 release=json.loads((Path(__file__).resolve().parents[3]/'release.json').read_text(encoding='utf8'))
 with tempfile.TemporaryDirectory() as folder:
  path=Path(folder)/'game.py'
  path.write_bytes(release['game'].encode())
  path.with_name('index.html').write_bytes(release['html'].encode())
  g=runpy.run_path(str(path))
  for n in range(2,9):exercise(g,n)
  exercise_catalog(g)
  exercise(g,8)
 print('PASS 2-8 players, turns, hidden cards and voice routing')

if __name__=='__main__':test_game()
