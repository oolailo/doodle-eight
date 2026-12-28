"""Exercises the generated game, including the shared account router."""
import json, re, runpy, subprocess, sys, tempfile, time, types
from pathlib import Path

base=Path(__file__).resolve().parents[2]
release=json.loads((base.parent/'release.json').read_text(encoding='utf8'))

def rejects(fn,*args,**kw):
 try:fn(*args,**kw)
 except ValueError:return
 raise AssertionError('expected rejection')

def exercise(g,n):
 api=g['game_modules']['relay']['play']
 clients=[]
 for i in range(n+1):
  token=f'{i+1:064x}'
  name='account'+str(i)
  clients.append(types.SimpleNamespace(headers={'Cookie':'__Host-player='+token,'Origin':'https://blueme-game.duckdns.org'}))
  g['player_sessions'][token]=(name,time.monotonic()+1000)
  g['nicknames'][name]='玩家'+str(i)
 code=api(clients[0],dict(a='create',public=True))['code']
 r=g['relay_rooms'][code]
 def act(i,a='poll',**kw):
  data=dict(code=code,a=a,game='relay',**kw)
  return g['selected_game'](data)['play'](clients[i],data)
 def submit(i,v,stamp=None):
  return act(i,'submit',value=v,stamp=stamp or r['stamp'])
 assert g['player_account'](clients[1],dict(action='lobby',game='relay'))['public'][0]['code']==code
 rejects(act,n)
 rejects(act,0,'start')
 for i in range(1,n):
  act(i,'join')
  act(i,'ready',ready=True)
 rejects(act,1,'start')
 initial=act(0)
 assert (initial['draw'],initial['guess'],initial['difficulty'])==(90,30,50)
 category=initial['available'][0]
 level=0 if n%2 else 2
 config=dict(draw=120,guess=15,cats=[category],difficulty=level*50)
 rejects(act,1,'settings',**config)
 for invalid in [dict(draw=1),dict(guess=True),dict(cats=[]),dict(cats=['无效分类']),dict(difficulty=101)]:
  rejects(act,0,'settings',**dict(config,**invalid))
 assert act(0)['draw']==90
 act(0,'settings',**config)
 assert config.items()<=act(1).items()
 act(0,'start')
 rejects(act,0,'settings',**config)
 assert g['relay_busy']()
 rejects(act,n,'join')
 prompts=[act(i)['prompt'] for i in range(n)]
 assert len(set(prompts))==n
 assert set(prompts)<={word for _,word in g['by_level'][level][category]}
 assert all(w not in g['hidden'] and any(w in pool for pool in g['banks'].values()) for w in prompts)
 steps=n+n%2
 previous=prompts
 for step in range(steps):
  stamp=r['stamp']
  values=[]
  for i in range(n):
   view=act(i)
   assert view['left']==(15 if step%2 else 120)
   assert view['phase']==('guess' if step%2 else 'draw')
   assert view['prompt']==previous[i] and not {'chain','chains','answers','results'} & view.keys()
   assert 'prompt' not in act(i,known=stamp)
   assert 'account' not in json.dumps(view)
   if step%2:
    rejects(submit,i,' ')
    value=f'猜词{step}_{i}'
   else:
    rejects(submit,i,[[1,9,900,0]])
    rejects(submit,i,[[8,10,0,0,30,40,19,1]])
    rejects(submit,i,[[1,9,0,0],[25,790,0,20,20,0,0]])
    value=[[1,9,i,step,60,70],[8,60,0,0,30,40,18,1],[25,0,0,30,40,100,100],[10,1,10,10,0,0,2,0]]
   values.append(value)
   submit(i,value)
   rejects(submit,i,value,stamp)
  previous=[values[-1]]+values[:-1]
 for c in range(n):
  state=act(0)
  assert state['phase']=='review' and state['index']==c and state['chain'][0]['value']==prompts[c]
  assert [v['by'] for v in state['chain'][1:]]==[(c+k)%n for k in range(steps)]
  ballot=1
  rejects(submit,0,ballot)
  r['started']-=3*steps
  assert act(0)['visible']==steps+1
  rejects(submit,0,[1,1])
  rejects(submit,0,0)
  for i in range(n):submit(i,ballot if i<(n//2 if c==1 else n-1) else -1)
 assert act(0)['phase']=='best'
 rejects(submit,0,'0-1')
 for i in range(n):submit(i,'0-1' if i%2 else '1-1' if n%2==0 or i==0 else 'skip')
 done=act(0)
 assert done['phase']=='done' and '0-1' in done['winners'] and done['results'][0]==[n-1,1]
 if n%2==0:
  assert set(done['winners'])=={'0-1','1-1'}
  assert done['results'][1]==[n//2,n//2]
 assert act(0,'again')['phase']=='wait'
 assert config.items()<=act(0).items()
 g['sync_categories']({'category_off':{'relay':[category]}})
 assert category not in act(0)['available']
 rejects(act,0,'settings',**config)
 g['sync_categories']({})
 for i in range(1,n):act(i,'ready',ready=True)
 act(0,'start')
 r['deadline']=0
 assert act(1)['phase']=='guess' and act(1)['prompt'] is None
 for _ in range(steps+n):
  r['deadline']=0
  view=act(0)
 assert view['phase']=='done' and not view['winners'] and view['results'][0]==[0,0]
 del g['relay_rooms'][code]

def test_relay():
 if sys.platform=='win32':sys.modules.setdefault('fcntl',types.ModuleType('fcntl'))
 with tempfile.TemporaryDirectory() as folder:
  path=Path(folder)/'game.py'
  path.write_bytes(release['game'].encode())
  path.with_name('index.html').write_bytes(release['html'].encode())
  g=runpy.run_path(str(path))
  page=g['party_page']('/?game=relay')
  assert b'function drawing()' in page and b'function renderWatch' not in page
  script=re.search(rb'<script>(.*?)</script>',page,re.S)[1]
  subprocess.run(['node','--check'],input=script,check=True)
  for n in (3,4,5,6,7,8):exercise(g,n)
  print('PASS drawing relay 3-8 players')

if __name__=='__main__':test_relay()
