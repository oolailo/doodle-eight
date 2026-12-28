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
  return act(i,'submit',value=v,stamp=stamp or act(i)['stamp'])
 assert g['player_account'](clients[1],dict(action='lobby',game='relay'))['public'][0]['code']==code
 rejects(act,n)
 rejects(act,0,'start')
 for i in range(1,n):
  act(i,'join')
  act(i,'ready',ready=True)
 if n==12:rejects(act,12,'join')
 seats=act(0)['players']
 assert len({p['face'] for p in seats})==n and act(1)['players']==seats
 if n<12:
  assert act(0,'move',seat=11)['host']
  assert act(0,'join')['players'][-1]['face']==seats[0]['face']
  act(0,'move',seat=0)
 member=g['game_modules']['relay']['member']
 target=dict(code=code,target=seats[1]['id'],nickname=seats[1]['nick'])
 assert member(target,None,'account0')=='account1'
 rejects(member,target,None,'account1')
 rejects(member,target,None,'account'+str(n))
 rejects(act,0,'move',seat=1)
 for a,b in [(0,1),(1,0)]:
  swap=act(a,'move',seat=1,target=seats[b]['id'])['swap']
  assert not swap['incoming'] and act(b)['swap']['incoming']
  rejects(act,a,'accept',request=swap['id'])
  rejects(act,2,'accept',request=swap['id'])
  act(b,'accept',request=swap['id'])
  assert act(0)['host'] and act(a)['players'][1]['face']==seats[a]['face']
  assert member(target,None,'account0')=='account1'
 assert act(0)['players']==seats
 request=act(0,'move',seat=1,target=seats[1]['id'])['swap']['id']
 act(1,'cancel',request=request)
 assert 'swap' not in act(0)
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
 rejects(act,0,'move',seat=1,target=seats[1]['id'])
 prompts=[act(i)['prompt'] for i in range(n)]
 assert len(set(prompts))==n
 assert set(prompts)<={word for _,word in g['by_level'][level][category]}
 assert all(w not in g['hidden'] and any(w in pool for pool in g['banks'].values()) for w in prompts)
 steps=n-n%2
 previous=prompts
 for step in range(steps):
  values=[]
  for i in range(n):
   view=act(i)
   stamp=view['stamp']
   assert view['left']==(15 if step%2 else 120)
   assert view['phase']==('guess' if step%2 else 'draw')
   assert view['prompt']==previous[i] and not {'chain','chains','answers','results'} & view.keys()
   assert 'prompt' not in act(i,known=stamp)
   assert 'account' not in json.dumps(view)
   if step%2:
    if step==1:
     word=prompts[(i-1)%n]
     assert view['wordLength']==len(word) and view['category']==category and view['subcategory']==g['hints'][category][word]
     mid=act(i,known=stamp)
     assert mid['subcategory']==g['hints'][category][word] and 'prompt' not in mid
    else:
     assert view['wordLength']==len(f'猜词{step-2}_{(i-2)%n}') and view['category'] is None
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
   if step==0 and i==0:
    assert act(0)['phase']=='pending' and 'prompt' not in act(0)
   if step==0 and i==1:
    assert act(1)['phase']=='guess' and act(1)['prompt']==values[0]
    assert act(2)['phase']=='draw'
  previous=[values[-1]]+values[:-1]
 for c in range(n):
  state=act(0)
  assert state['phase']=='review' and state['index']==c and state['chain'][0]['value']==prompts[c]
  assert [v['by'] for v in state['chain'][1:]]==[(c+k)%n for k in range(steps)]
  assert len({v['by'] for v in state['chain'][1:]})==steps<=n
  ballot=1
  rejects(submit,0,ballot)
  r['started']-=3*steps
  r['deadline']-=3*steps
  assert act(0)['visible']==steps+1 and act(0)['left']==15
  rejects(submit,0,[1,1])
  rejects(submit,0,0)
  for i in range(n):submit(i,ballot if i<(n//2 if c==1 else n-1) else -1)
  gallery=act(0)
  assert gallery['phase']=='best' and gallery['left']==15 and gallery['index']==c
  assert len(gallery['works'])==steps//2 and 'chains' not in gallery
  key=f'{c}-1'
  rejects(submit,c,key)
  rejects(submit,c,f'{(c+1)%n}-1')
  for i in range(n):
   submit(i,key if i!=c and c<(2 if n%2==0 else 1) else 'skip')
 done=act(0)
 assert done['phase']=='done' and len(done['works'])==1 and 'chains' not in done
 assert done['works'][0]['likes']==n-1 and r['results'][0]==[n-1,1]
 assert done['works'][0]['key'] in (['0-1','1-1'] if n%2==0 else ['0-1'])
 assert len(r['winners'])==1
 if n%2==0:assert r['results'][1]==[n//2,n//2]
 assert act(0,'again')['phase']=='wait'
 assert config.items()<=act(0).items()
 g['sync_categories']({'category_off':{'relay':[category]}})
 assert category not in act(0)['available']
 rejects(act,0,'settings',**config)
 g['sync_categories']({})
 for i in range(1,n):act(i,'ready',ready=True)
 act(0,'start')
 # A quick pair passes a book twice while other seats are still drawing.
 first=act(0)
 submit(0,[[1,9,20,20]])
 assert act(0)['phase']=='pending'
 slow=act(2)
 deadline=r['tasks'][2]['deadline']
 submit(1,[[2,9,30,30]])
 incoming=act(1)
 assert incoming['phase']=='guess' and incoming['left']==15
 assert act(1,'join')['stamp']==incoming['stamp']
 submit(1,'快猜')
 assert act(2)['phase']=='draw' and act(2)['step']==0
 assert act(2)['stamp']==slow['stamp'] and r['tasks'][2]['deadline']==deadline
 assert r['chains'][0][-1]['value']=='快猜'
 r['tasks'][2]['deadline']=0
 assert act(2)['phase']=='guess' and act(2)['prompt']==[[2,9,30,30]]
 assert act(0)['stamp']!=first['stamp']
 if steps>2:
  submit(2,'下一题')
  assert act(2)['prompt']=='快猜' and act(2)['left']==120
 for _ in range(2*steps):
  if r['phase']!='play':break
  for task in r['tasks']:
   if task['deadline'] is not None:task['deadline']=0
  view=act(0)
 assert r['phase']=='review'
 for c in range(n):
  assert r['index']==c
  if not r['chains'][c][-1]['value']:
   assert abs(r['deadline']-r['started']-3*steps-15)<0.001
   r['started']-=3*steps
   for i in range(n):submit(i,1 if i==0 else -1)
   assert r['results'][c]==[1,n-1]
  else:
   r['deadline']=0
   act(0)
  if r['phase']=='best':
   assert r['deadline']-r['started']==15
   r['deadline']=0
   act(0)
 view=act(0)
 assert view['phase']=='done' and not view['works'] and r['results'][-1]==[1,n-1]
 del g['relay_rooms'][code]

def test_relay():
 if sys.platform=='win32':sys.modules.setdefault('fcntl',types.ModuleType('fcntl'))
 with tempfile.TemporaryDirectory() as folder:
  path=Path(folder)/'game.py'
  path.write_bytes(release['game'].encode())
  path.with_name('index.html').write_bytes(release['html'].encode())
  g=runpy.run_path(str(path))
  sys.path.insert(0,str(base))
  from test_bank import sample_rows
  g['load_bank'](sample_rows())
  page=g['party_page']('/?game=relay')
  assert b'function drawing()' in page and b'function renderWatch' not in page
  script=re.search(rb'<script>(.*?)</script>',page,re.S)[1]
  subprocess.run(['node','--check'],input=script,check=True)
  for n in range(3,13):exercise(g,n)
  print('PASS drawing relay 3-12 players')

if __name__=='__main__':test_relay()
