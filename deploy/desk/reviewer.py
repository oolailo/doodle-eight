"""Run as sentinelx. No inbound ports. Only staged edits are exported."""
import sys,os,sqlite3,json,time,urllib.request,fcntl,re,secrets,unicodedata,collections
from pathlib import Path
os.umask(0o077)
root=Path(__file__).resolve().parent
game=Path('/srv/doodlebox/1/current/game.py')
db=sqlite3.connect(root/'reviews.db',timeout=5)
db.row_factory=sqlite3.Row
db.executescript("""
PRAGMA journal_mode=WAL;
CREATE TABLE IF NOT EXISTS devices(device TEXT PRIMARY KEY,code TEXT UNIQUE,expires INT,until INT);
CREATE TABLE IF NOT EXISTS words(w TEXT PRIMARY KEY,c TEXT,h TEXT,t TEXT,paused INT DEFAULT 0);
CREATE TABLE IF NOT EXISTS votes(pic TEXT,seat INT,w TEXT,tag TEXT,closed INT DEFAULT 0,PRIMARY KEY(pic,seat));
CREATE INDEX IF NOT EXISTS byword ON votes(w);
CREATE TABLE IF NOT EXISTS rounds(pic TEXT PRIMARY KEY,w TEXT,hit INT);
CREATE TABLE IF NOT EXISTS queue(id INTEGER PRIMARY KEY,src TEXT,w TEXT,c TEXT,h TEXT,t TEXT,note TEXT,status TEXT DEFAULT '待审',reason TEXT DEFAULT '',reviewer TEXT DEFAULT '',ts INT);
CREATE TABLE IF NOT EXISTS log(id INTEGER PRIMARY KEY,ts INT,action TEXT,word TEXT,who TEXT);
CREATE TABLE IF NOT EXISTS receipts(id TEXT PRIMARY KEY,ts INT,result TEXT);
""")
levels=['简单','普通','困难']
checks=['分类','难度','词形','近义重复','可绘画性','提示泄题']
tags=['好题','分类异常','太难','太简单','题目不好']
def one(sql,*args):return db.execute(sql,args).fetchone()
def run(sql,*args):return db.execute(sql,args)
def log(a,w,who):run('insert into log(ts,action,word,who) values(?,?,?,?)',int(time.time()),a,w,who[:8])
def init(path):
 global cats,aliases
 packs=json.loads(next(l for l in path.read_text().splitlines() if l.startswith('packs='))[6:])
 if not packs:raise RuntimeError('Historical release requires encrypted recovery')
 rows=[(w,c,h,levels[i]) for c,g in packs.items() for h,tiers in g.items() for i,s in enumerate(tiers) for w in s.split()]
 cats=list(packs)
 aliases=set(json.loads((root/'aliases.json').read_text()))
 with db:
  db.executemany('insert into words(w,c,h,t) values(?,?,?,?) on conflict(w) do update set c=excluded.c,h=excluded.h,t=excluded.t',rows)
  run('create temp table present(w TEXT PRIMARY KEY)')
  db.executemany('insert into present values(?)',[(r[0],) for r in rows])
  run('delete from words where w not in (select w from present)')
  if not one('select 1 from queue'):
   pass
def require(ok,msg):
 if not ok:raise ValueError(msg)
def clean(d,k,n):
 s=d[k].strip()
 require(0<len(s)<=n and not re.search(r'[\x00-\x1f]',s),'请检查输入长度和格式')
 return s
def norm(s):return ''.join(x for x in unicodedata.normalize('NFKC',s).casefold() if x.isalnum())
def request(d):
 op=d['op'];now=int(time.time())
 if op=='round':
  run('insert or ignore into rounds values(?,?,?)',d['pic'],d['word'],d['hit'])
  return {'ok':True}
 if op=='vote':
  run('insert or ignore into votes(pic,seat,w,tag) values(?,?,?,?)',d['pic'],d['seat'],d['word'],d['tag'])
  return {'tag':one('select tag from votes where pic=? and seat=?',d['pic'],d['seat'])[0]}
 dev=d['device']
 auth=one('select 1 from devices where device=? and until>?',dev,now)
 if not auth:
  if op!='pair':return {'login':True}
  run('delete from devices where expires<? and until<?',now,now)
  row=one('select code from devices where device=? and expires>?',dev,now)
  if not row:
   require(one('select count(*) from devices')[0]<100,'请稍后重试')
   code=secrets.token_hex(6).upper()
   run('insert or replace into devices values(?,?,?,0)',dev,code,now+600)
  return {'login':True,'code':row[0] if row else code}
 if op=='status' or op=='pair':return {'ok':True,'cats':cats}
 if op=='logout':
  run('delete from devices where device=?',dev)
  return {'login':True}
 if op=='list':
  tab=d.get('tab');q='%'+str(d.get('q',''))[:40]+'%'
  args=[q];page=max(0,min(500,int(d.get('page',0))))
  summary=[one('select count(*) from '+s)[0] for s in ['words where paused=0',"queue where status in ('待审','存疑')",'votes where closed=0','rounds','words where paused=1']]
  if tab=='queue':
   sql="select * from queue where (w like ? or src like ?)";args.append(q)
   order="status='待审' desc,status='存疑' desc,id desc"
   if d.get('status'):sql+=' and status=?';args.append(d['status'])
  else:
   sql="""select a.*,coalesce(v.n,0) n,coalesce(v.todo,0) todo,v.good,v.badcat,v.hard,v.easy,v.bad,r.games,r.hit from words a
   left join (select w,count(*) n,sum(closed=0) todo,sum(tag='好题') good,sum(tag='分类异常') badcat,sum(tag='太难') hard,sum(tag='太简单') easy,sum(tag='题目不好') bad from votes group by w) v using(w)
   left join (select w,count(*) games,sum(hit) hit from rounds group by w) r using(w) where a.w like ?"""
   order='todo desc,n desc,games desc,a.rowid'
   if tab=='feedback':
    sql+=' and v.n>0'
    if d.get('open'):sql+=' and v.todo>0'
    if d.get('tag') in tags:sql+=' and v.'+['good','badcat','hard','easy','bad'][tags.index(d['tag'])]+'>0'
   elif d.get('status') in ('启用','停用'):sql+=' and paused=?';args.append(int(d['status']=='停用'))
  for k in ['c','t']:
   if d.get(k):sql+=' and '+k+'=?';args.append(d[k])
  total=one('select count(*) from ('+sql+')',*args)[0]
  rows=[dict(r) for r in run(sql+' order by '+order+' limit 20 offset ?',*args,page*20)]
  return dict(summary=summary,rows=rows,total=total)
 if op=='export':
  data=[dict(r) for r in run("select * from queue where status='通过' order by id limit 501 offset ?",max(0,int(d.get('offset',0))))]
  return dict(rows=data[:500],more=len(data)>500)
 if op=='submit':
  w=clean(d,'w',32);c=d['c'];h=clean(d,'h',16);t=d['t'];src=d['src'];note=clean(d,'note',120)
  require(c in cats and t in levels and norm(w) and norm(h) and not re.search(r'[\s,，<>]',w+h),'分类、词形或难度有误')
  require(norm(w) not in norm(c+h),'提示包含答案')
  old=one('select * from words where w=?',src)
  require(not src or (old and [w,c,h,t]!=list(old)[:4]),'没有变化或原题不存在')
  require(norm(w) not in aliases and not any(norm(a[0])==norm(w) and a[0]!=src for a in run('select w from words')),'词库或已登记别名中存在同名题')
  require(not any(norm(a[0])==norm(w) or (src and a[1]==src) for a in run("select w,src from queue where status!='驳回'")),'队列中已有此题或修改')
  run('insert into queue(src,w,c,h,t,note,ts) values(?,?,?,?,?,?,?)',src,w,c,h,t,note,now)
  log('预补充' if not src else '修订',w,dev)
 elif op=='review':
  row=one('select * from queue where id=?',d['id']);status=d['status']
  require(row and row['status'] in ('待审','存疑') and status in ('通过','存疑','驳回'),'当前状态不允许审核')
  require(status!='通过' or d.get('checks')==checks,'请逐项完成六项检查')
  run('update queue set status=?,reason=?,reviewer=? where id=?',status,clean(d,'reason',160),dev[:8],row['id'])
  log(status,row['w'],dev)
 elif op in ('pause','resolve'):
  w=d['w'];row=one('select * from words where w=?',w);require(row,'题目不存在')
  if op=='pause':
   if not row['paused']:
    require(one('select count(*) from words where paused=1')[0]<500,'请整理停用列表')
    require(one('select count(*) from words where paused=0 and c=? and t=?',row['c'],row['t'])[0]>12,'每类每档需至少保留12题，请先审核替代题')
   run('update words set paused=? where w=?',int(bool(d['pause'])),w)
   log('停用' if d['pause'] else '恢复',w,dev)
  else:
   run('update votes set closed=1 where w=?',w);log('处理反馈',w,dev)
 else:raise ValueError('未知操作')
 return {'ok':True}
def worker():
 init(game)
 key=(root.parent/'clipenv/local.key').read_text().strip()
 results={};last=0
 while True:
  try:
   payload=dict(token=key,results=results,hidden=[r[0] for r in run('select w from words where paused=1')])
   req=urllib.request.Request('http://127.0.0.1:18781/desk-sync',json.dumps(payload,ensure_ascii=False).encode(),{'Content-Type':'application/json'})
   with urllib.request.urlopen(req,timeout=9) as resp:tasks=json.load(resp)['tasks']
   results={}
   for ref,d in tasks.items():
    try:
     with db:
      saved=one('select result from receipts where id=?',ref)
      result=json.loads(saved[0]) if saved else request(d)
      if not saved and d['op'] in ('pause','submit','review','resolve'):
       run('insert into receipts values(?,?,?)',ref,int(time.time()),json.dumps(result))
      results[ref]=result
    except ValueError as e:results[ref]={'error':str(e)[:100]}
    except Exception:results[ref]={'error':'请求参数有误'}
   if time.time()-last>3600:
    with db:run('delete from receipts where ts<?',int(time.time())-3600)
    last=time.time()
  except Exception as e:
   print(type(e).__name__,flush=True);time.sleep(3)
if __name__=='__main__':
 if len(sys.argv)==3 and sys.argv[1]=='approve':
  with db:
   now=int(time.time())
   require(run('update devices set until=?,expires=0 where code=? and expires>?',(now+2592000),sys.argv[2].upper(),now).rowcount==1,'配对码已失效')
  print('已授权此设备 30 天')
 else:
  lock=open(root/'worker.lock','w')
  try:fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
  except BlockingIOError:sys.exit()
  worker()
