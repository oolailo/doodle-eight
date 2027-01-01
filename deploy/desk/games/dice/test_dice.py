"""Exercise the packaged game with isolated sessions."""
import json,runpy,sys,tempfile,time,types
from pathlib import Path

def exercise(g,n):
 clients=[]
 for i in range(n+1):
  token=f'{i+1:064x}'
  name='dice'+str(i)
  g['player_sessions'][token]=(name,time.monotonic()+600)
  g['nicknames'][name]='玩家'+str(i)
  clients.append(types.SimpleNamespace(headers={'Cookie':'__Host-player='+token,'Origin':'https://blueme-game.duckdns.org'}))
 play=g['game_modules']['dice']['play']
 created=play(clients[0],dict(a='create',public=True))
 code=created['code']
 room=g['dice_rooms'][code]
 def act(i,a='poll',**kw):
  return play(clients[i],dict(a=a,code=code,stamp=room['stamp'],**kw))
 def reject(*args,**kw):
  try:act(*args,**kw)
  except ValueError:return
  raise AssertionError(args)
 assert g['dice_lobby']('dice1')[0]['code']==code
 reject(0,'start')
 for i in range(1,n):act(i,'join')
 if n==8:reject(n,'join')
 reject(1,'rounds',value=3)
 for x in (True,0,11):reject(0,'rounds',value=x)
 act(0,'rounds',value=2)
 for i in range(1,n):act(i,'ready')
 act(0,'start')
 totals=[0]*n
 for rnd in (1,2):
  reject(0,'confirm',rolls=0)
  for i in range(n):
   first=act(i,'roll',rolls=0)
   assert len(first['hand'])==5 and first['round']==rnd
   assert 'results' not in first and not any('hand' in p for p in first['players'])
   assert act(i,'join')['hand']==first['hand']
   if i==0:
    for bad in ([],[0,0],[5],[-1],[True],['3']):reject(i,'roll',rolls=1,indices=bad)
    second=act(i,'roll',rolls=1,indices=[0,2])
    assert all(first['hand'][k]==second['hand'][k] for k in [1,3,4])
    reject(i,'roll',rolls=1,indices=[1])
    first=act(i,'roll',rolls=2,indices=list(range(5)))
    reject(i,'roll',rolls=3,indices=[3])
   totals[i]+=first['points']
   result=act(i,'confirm',rolls=first['rolls'])
   if i<n-1:
    assert result['phase']=='play' and 'results' not in result
    reject(i,'roll',rolls=first['rolls'],indices=[1])
    reject(i,'confirm',rolls=first['rolls'])
  assert result['phase']==('done' if rnd==2 else 'reveal')
  assert [p['score'] for p in result['players']]==totals
  assert all(act(i)['results']==result['results'] for i in range(n))
  assert len(result['results'])==n
  if rnd==1:
   reject(1,'next')
   act(0,'next')
 assert act(0,'again')['phase']=='wait'
 del g['dice_rooms'][code]

def test_dice():
 if sys.platform=='win32':sys.modules.setdefault('fcntl',types.ModuleType('fcntl'))
 release=json.loads((Path(__file__).resolve().parents[3]/'release.json').read_text(encoding='utf8'))
 with tempfile.TemporaryDirectory() as folder:
  path=Path(folder)/'game.py'
  path.write_bytes(release['game'].encode())
  path.with_name('index.html').write_bytes(release['html'].encode())
  g=runpy.run_path(str(path))
  assert g['party_page']('/?game=dice')==g['DICE_PAGE']
  for hand,score in [('54132',500),('65432',750),('11111',4000),('55551',1100),('33315',450),('22446',0),('15156',300),('66666',2400)]:
   assert g['dice_score'](list(map(int,hand)))[0]==score
  for n in range(2,9):exercise(g,n)
 print('PASS dice scoring, 2-8 players, private rolls, selective rerolls and simultaneous reveal')

if __name__=='__main__':test_dice()
