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
 history=[[] for _ in range(n)]
 for rnd in (1,2):
  assert all(p['live'] is None for p in act(0)['players'])
  reject(0,'confirm',rolls=0)
  for i in range(n):
   def throw(values,rolls,indices=None,choice=0):
    from unittest.mock import patch
    with patch.object(g['secrets'],'randbelow',side_effect=[v-1 for v in values]):
     return act(i,'roll',rolls=rolls,indices=indices,choice=choice)
   first=throw([1,1,1,2,3,4],0)
   assert first['options']['7']==[(1000,'1点×3'),(300,'单1 + 单1 + 单1')]
   assert 'results' not in first and not any('hand' in p for p in first['players'])
   assert act(i,'join')['hand']==first['hand']
   if i==0:
    for bad in ([],[0,0],[6],[-1],[True],['3'],[0,3]):reject(i,'roll',rolls=1,indices=bad)
    second=throw([1,2,3,4,6],1,[0])
    assert second['locked']==1 and second['points']==100
    assert act(1)['players'][0]['live']==100
    assert act(0,'join')['locked']==1
    reject(i,'roll',rolls=2,indices=[0])
    reject(i,'confirm',rolls=2,indices=[0,1])
    reject(i,'roll',rolls=1,indices=[1])
    if rnd==1:
     for k in range(1,5):
      throw([1]*(5-k),k+1,[k])
     hot=throw([1,2,3,4,5,6],6,[5])
     assert hot['locked']==0 and hot['points']==600 and hot['rolls']==7
     assert act(i,'join')['hand']==[1,2,3,4,5,6]
     reject(i,'roll',rolls=6,indices=[5])
     hot=throw([2,2,2,6,6,6],7,list(range(6)))
     assert hot['points']==2100 and hot['locked']==0
     assert [h['points'] for h in hot['hot']]==[600,1500]
     assert [h['hand'] for h in hot['hot']]==[[1]*6,[1,2,3,4,5,6]]
     assert act(i,'join')['hot']==hot['hot']
     assert act(1)['hot']==[] and 'hot' not in act(1)['players'][0]
     result=act(i,'confirm',rolls=8,indices=list(range(6)))
     earned=2900
    else:
     result=throw([2,2,3,4],2,[1])
     assert result['players'][0]['bust'] and result['points']==0
     earned=0
   elif i==1 and rnd==2:
    throw([2,2,2],1,[0,1,2])
    result=throw([2,2,3,3,4,6],2,[3,4,5])
    assert room['people']['dice1']['bust']
    earned=0
   else:
    result=act(i,'confirm',rolls=1,indices=[0,1,2],choice=i%2)
    earned=300 if i%2 else 1000
   totals[i]+=earned
   history[i].append(earned)
   if i<n-1:
    assert result['phase']=='play' and 'results' not in result
    reject(i,'roll',rolls=result['rolls'],indices=[1])
  assert result['phase']==('done' if rnd==2 else 'reveal')
  assert [p['score'] for p in result['players']]==totals
  assert all(act(i)['results']==result['results'] for i in range(n))
  assert len(result['results'])==n
  by_id={x['id']:x for x in act(1,'join')['results']}
  for i,p in enumerate(result['players']):
   row=by_id[p['id']]
   assert row['history']==history[i] and row['score']==sum(row['history'])
  winner=by_id[result['players'][0]['id']]
  if rnd==2:
   busted=by_id[result['players'][1]['id']]
   assert busted['points']==0 and busted['hot'][0]['points']==1200
   assert not winner['hot']
  if rnd==1:
   assert winner['hot']==hot['hot'] and winner['subtotal']==800
   reject(1,'next')
   act(0,'next')
 assert act(0,'again')['phase']=='wait'
 assert all(not p['history'] and not p['score'] for p in room['people'].values())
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
  for hand,score in [('541322',500),('654322',750),('111112',4000),('555512',1100),
                     ('333152',450),('224466',0),('151562',300),('666662',2400),
                     ('615432',1500),('123451',600),('234565',800),('222666',800),
                     ('111111',8000),('666666',4800)]:
   options=g['dice_options'](list(map(int,hand)),0)
   assert max((v[0][0] for v in options.values()),default=0)==score
  for n in range(2,9):exercise(g,n)
 print('PASS dice scoring, 2-8 players, private rolls, selective rerolls and simultaneous reveal')

if __name__=='__main__':test_dice()
