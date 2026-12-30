"""Run as sentinelx. No inbound ports. Only staged edits are exported."""
import sys,os,sqlite3,json,time,urllib.request,fcntl,re,secrets,unicodedata,collections,hashlib
from pathlib import Path
os.umask(0o077)
root=Path(__file__).resolve().parent
db=sqlite3.connect(root/'reviews.db',timeout=5)
db.row_factory=sqlite3.Row
db.execute("attach database ? as authdb",(str(root/'player_sessions.db'),))
db.executescript("""
CREATE TABLE IF NOT EXISTS authdb.sessions(digest TEXT PRIMARY KEY,name TEXT,expires INTEGER);
PRAGMA journal_mode=WAL;
CREATE TABLE IF NOT EXISTS who_groups(id INTEGER PRIMARY KEY AUTOINCREMENT,title TEXT NOT NULL UNIQUE COLLATE NOCASE,enabled INTEGER NOT NULL DEFAULT 1);
CREATE TABLE IF NOT EXISTS who_cards(id INTEGER PRIMARY KEY AUTOINCREMENT,gid INTEGER NOT NULL REFERENCES who_groups(id),name TEXT NOT NULL,normalized TEXT NOT NULL UNIQUE,image TEXT NOT NULL,enabled INTEGER NOT NULL DEFAULT 1);
CREATE INDEX IF NOT EXISTS who_group_idx ON who_cards(gid,enabled);
CREATE TABLE IF NOT EXISTS who_meta(id INTEGER PRIMARY KEY CHECK(id=1),rev INTEGER NOT NULL);
INSERT OR IGNORE INTO who_meta VALUES(1,1);
CREATE TABLE IF NOT EXISTS match_stats(
 name TEXT COLLATE NOCASE NOT NULL, match_id TEXT NOT NULL,
 rounds INTEGER NOT NULL, score INTEGER NOT NULL, likes INTEGER NOT NULL,
 PRIMARY KEY(name,match_id));
CREATE TABLE IF NOT EXISTS players(name TEXT PRIMARY KEY COLLATE NOCASE,salt BLOB NOT NULL,verifier BLOB NOT NULL);
CREATE TABLE IF NOT EXISTS friendships(
 id INTEGER PRIMARY KEY AUTOINCREMENT, sender TEXT NOT NULL, recipient TEXT NOT NULL,
 accepted INTEGER NOT NULL DEFAULT 0, CHECK(sender<>recipient), UNIQUE(sender,recipient));
CREATE INDEX IF NOT EXISTS by_recipient ON friendships(recipient);
CREATE TABLE IF NOT EXISTS devices(device TEXT PRIMARY KEY,code TEXT UNIQUE,expires INT,until INT);
CREATE TABLE IF NOT EXISTS word_aliases(alias TEXT PRIMARY KEY);
CREATE TABLE IF NOT EXISTS words(w TEXT PRIMARY KEY,c TEXT,h TEXT,t TEXT,paused INT DEFAULT 0);
CREATE TABLE IF NOT EXISTS extra_categories(c TEXT PRIMARY KEY);
CREATE TABLE IF NOT EXISTS category_off(game TEXT,c TEXT,PRIMARY KEY(game,c));
CREATE TABLE IF NOT EXISTS relay_stats(
 match_id TEXT NOT NULL,ts INTEGER NOT NULL,name TEXT COLLATE NOCASE NOT NULL,
 art INTEGER,guesses INTEGER,correct INTEGER,yes_votes INTEGER,no_votes INTEGER,art_votes INTEGER,best INTEGER,
 PRIMARY KEY(match_id,name));
CREATE INDEX IF NOT EXISTS relay_by_player ON relay_stats(name);
CREATE TABLE IF NOT EXISTS votes(pic TEXT,seat INT,w TEXT,tag TEXT,closed INT DEFAULT 0,PRIMARY KEY(pic,seat));
CREATE INDEX IF NOT EXISTS byword ON votes(w);
CREATE TABLE IF NOT EXISTS rounds(pic TEXT PRIMARY KEY,w TEXT,hit INT);
CREATE TABLE IF NOT EXISTS queue(id INTEGER PRIMARY KEY,src TEXT,w TEXT,c TEXT,h TEXT,t TEXT,note TEXT,status TEXT DEFAULT '待审',reason TEXT DEFAULT '',reviewer TEXT DEFAULT '',ts INT);
CREATE TABLE IF NOT EXISTS log(id INTEGER PRIMARY KEY,ts INT,action TEXT,word TEXT,who TEXT);
CREATE TABLE IF NOT EXISTS receipts(id TEXT PRIMARY KEY,ts INT,result TEXT);
""")
with db:
 if 'nickname' not in {r['name'] for r in db.execute('pragma table_info(players)')}:
  db.execute('alter table players add column nickname text collate nocase')
 db.execute('update players set nickname=name where nickname is null')
 db.execute('create unique index if not exists player_nickname on players(nickname collate nocase)')
for table,column in [('players','created'),('players','last_login'),('players','disabled'),('votes','submitted'),('match_stats','hits'),('match_stats','draw_hits')]:
 if column not in {r['name'] for r in db.execute(f'pragma table_info({table})')}:
  db.execute(f'alter table {table} add column {column} integer not null default 0')
levels=['简单','普通','困难']
checks=['分类','难度','词形','近义重复','可绘画性','提示泄题']
tags=['好题','分类异常','太难','太简单','题目不好']
def one(sql,*args):return db.execute(sql,args).fetchone()
def run(sql,*args):return db.execute(sql,args)
def log(a,w,who):run('insert into log(ts,action,word,who) values(?,?,?,?)',int(time.time()),a,w,who[:8])
def init(path=None):
 global cats,aliases
 if not one('select 1 from words'):raise RuntimeError('Restore reviews.db before startup')
 cats=list(dict.fromkeys([r[0] for r in run('select distinct c from words order by rowid')]+
                         ['诗词歌赋']+[r[0] for r in run('select c from extra_categories order by c')]))
 aliases={r[0] for r in run('select alias from word_aliases')}
def word_rows():
 return [(w,c,h,levels.index(t)) for w,c,h,t in run('select w,c,h,t from words order by rowid')]
def require(ok,msg):
 if not ok:raise ValueError(msg)
def clean(d,k,n):
 s=d[k].strip()
 require(0<len(s)<=n and not re.search(r'[\x00-\x1f]',s),'请检查输入长度和格式')
 return s
def norm(s):return ''.join(x for x in unicodedata.normalize('NFKC',s).casefold() if x.isalnum())
def check_nickname(value,owner=None):
 nickname=value.strip() if isinstance(value,str) else ''
 require(re.fullmatch(r'[a-zA-Z0-9_\u4e00-\u9fff]{2,10}',nickname),'昵称需为 2–10 位汉字、字母、数字或下划线')
 existing=one('select name from players where nickname=?',nickname)
 require(not existing or existing['name']==owner,'昵称已被使用，请换一个')
 return nickname

def password_verifier(password,salt):
 return hashlib.scrypt(password.encode(),salt=salt,n=32768,r=8,p=3,maxmem=64*1024*1024)

def replace_password(name,new):
 salt=secrets.token_bytes(16)
 run('update players set salt=?,verifier=? where name=?',salt,password_verifier(new,salt),name)
 run('delete from authdb.sessions where name=?',name)

def change_password(d,now):
 row=one("""select p.* from players p join authdb.sessions s on s.name=p.name
            where s.digest=? and s.expires>? and p.name=? and p.disabled=0""",d['previous'],now,d['name'])
 require(row,'登录已失效，请重新登录')
 old,new=d['password'],d['newPassword']
 require(8<=len(new)<=128 and new.strip(),'新密码需为 8–128 个字符')
 require(secrets.compare_digest(row['verifier'],password_verifier(old,row['salt'])),'当前密码错误')
 require(old!=new,'新密码不能与当前密码相同')
 replace_password(row['name'],new)
 run('insert into authdb.sessions values(?,?,?)',d['digest'],row['name'],now+86400)
 return {'ok':True}

def player_login(d):
 name=d['name']
 password=d['password']
 require(re.fullmatch(r'[a-zA-Z0-9_\u4e00-\u9fff]{2,10}',name),'账号名需为 2–10 位汉字、字母、数字或下划线')
 require(8<=len(password)<=128 and password.strip(),'密码需为 8–128 个字符')
 row=one('select * from players where name=?',name)
 salt=row['salt'] if row else secrets.token_bytes(16)
 verifier=password_verifier(password,salt)
 if d['op']=='player_register':
  require(not row,'账号名已被注册')
  now=int(time.time())
  nickname=check_nickname(d.get('nickname',name))
  run('insert into players(name,salt,verifier,created,last_login,nickname) values(?,?,?,?,?,?)',name,salt,verifier,now,now,nickname)
  return {'name':name,'nickname':nickname}
 require(row and secrets.compare_digest(row['verifier'],verifier),'账号名或密码错误')
 require(not row['disabled'],'账号已停用，请联系管理员')
 run('update players set last_login=? where name=?',int(time.time()),name)
 return {'name':row['name'],'nickname':row['nickname']}

def player_stats(name):
 return dict(one("""select count(*) games,coalesce(sum(rounds),0) rounds,
                  coalesce(sum(score),0) score,coalesce(sum(likes),0) likes,
                  coalesce(sum(hits),0) hits,coalesce(sum(draw_hits),0) draw_hits
                  from match_stats where name=?""",name))

def friendships(d):
 name,cmd=d['name'],d['cmd']
 require(one('select 1 from players where name=? and disabled=0',name),'账号不可用')
 if cmd=='add':
  if 'peer' in d:
   peer=one('select name from players where name=? and disabled=0',d['peer'])
  else:peer=one('select name from players where nickname=? and disabled=0',clean(d,'nickname',10))
  require(peer,'未找到该昵称')
  other=peer[0]
  require(other!=name,'不能添加自己')
  existing=one('select accepted,sender from friendships where (sender=? and recipient=?) or (sender=? and recipient=?)',name,other,other,name)
  if existing:
   if existing['accepted']:raise ValueError('你们已经是好友了')
   raise ValueError('申请已发送，等待对方同意' if existing['sender']==name else '对方已申请加你为好友，请在好友清单中确认')
  for user in (name,other):
   require(one('select count(*) from friendships where sender=? or recipient=?',user,user)[0]<100,'好友或申请已满')
  run('insert into friendships(sender,recipient) values(?,?)',name,other)
 elif cmd in ('accept','remove'):
  if cmd=='accept':
   changed=run('update friendships set accepted=1 where id=? and recipient=? and accepted=0',d['id'],name)
  else:
   changed=run('delete from friendships where id=? and (sender=? or recipient=?)',d['id'],name,name)
  require(changed.rowcount,'好友关系已变化，请刷新')
 else:require(cmd in ('list','invite'),'无效操作')
 rows=run("""select f.id,f.accepted,f.recipient=? incoming,p.name,p.nickname
             from friendships f join players p on p.name=case when f.sender=? then f.recipient else f.sender end
             where (f.sender=? or f.recipient=?) and p.disabled=0
             order by accepted,incoming desc,p.nickname""",name,name,name,name)
 return dict(friends=[dict(row) for row in rows])

def disabled_categories():
 return {game:[row[0] for row in run('select c from category_off where game=?',game)] for game in ('draw','relay')}

def category_rows():
 off=disabled_categories()
 rows={c:dict(c=c,active=0,paused=0,levels=[0,0,0],pending=0,feedback=0,
              disabled=[game for game in off if c in off[game]]) for c in cats}
 for c,t,paused,n in run('select c,t,paused,count(*) from words group by c,t,paused'):
  if c not in rows:continue
  rows[c]['paused' if paused else 'active']+=n
  if not paused:rows[c]['levels'][levels.index(t)]+=n
 for c,n in run("select c,count(*) from queue where status in ('待审','存疑') group by c"):
  if c in rows:rows[c]['pending']=n
 for c,n in run('select c,count(*) from votes join words using(w) where closed=0 group by c'):
  if c in rows:rows[c]['feedback']=n
 return list(rows.values())

def who_image(v):
 import base64
 require(isinstance(v,str) and 0<len(v)<=24000,'请提供图片或图标')
 if v.startswith('data:'):
  m=re.fullmatch('data:image/(png|jpeg|webp);base64,([a-zA-Z0-9+/=]+)',v)
  require(m,'仅支持 PNG、JPEG 和 WebP')
  data=base64.b64decode(m[2],validate=True)
  require(data.startswith({'png':b'\x89PNG\r\n\x1a\n','jpeg':b'\xff\xd8\xff','webp':b'RIFF'}[m[1]]) and (m[1]!='webp' or data[8:12]==b'WEBP'),'图片格式错误')
 else:require(len(v)<=12 and not re.search(r'[<>\s:]',v),'图标格式错误')
 return v

def who_admin(d,dev):
 action=d.get('action')
 rev=one('select rev from who_meta')[0]
 if action=='list':
  groups=[dict(r) for r in run('select g.*,count(c.id) total,coalesce(sum(c.enabled),0) active from who_groups g left join who_cards c on g.id=c.gid group by g.id order by g.id')]
  args=(d.get('c',''),d.get('q','').strip(),{'启用':1,'停用':0}.get(d.get('status'),-1))
  sql=""" from who_cards c join who_groups g on g.id=c.gid where (?1='' or g.title=?1)
   and instr(lower(c.name),lower(?2))>0 and (?3=-1 or c.enabled=?3)"""
  total=one('select count(*)'+sql,*args)[0]
  rows=[dict(r) for r in run('select c.*,g.title'+sql+' order by c.id desc limit 20 offset ?',*args,max(0,int(d.get('page',0)))*20)]
  sprite=''
  for x in rows:
   if x['image'].startswith('sprite:'):
    prefix,sprite=x['image'].rsplit(':',1)
    x['image']=prefix+':'
  return dict(rev=rev,groups=groups,rows=rows,total=total,sprite=sprite)
 require(d.get('rev')==rev,'题库已更新，请刷新后重试')
 k=d.get('id')
 on=d.get('enabled',True)
 require(type(on)==bool,'状态无效')
 if action in ('group','drop_group'):
  old=one('select title from who_groups where id=?',k)
  require(not k or old,'分类不存在')
  if action=='drop_group':
   require(old and not one('select 1 from who_cards where gid=?',k),'只能删除空分类')
   run('delete from who_groups where id=?',k)
   label=old[0]
  else:
   label=clean(d,'title',16)
   require(re.fullmatch(r'[一-鿿A-Za-z0-9· ]+',label),'请用汉字、数字或字母命名')
   require(not one('select 1 from who_groups where title=? and id<>?',label,k or 0),'分类名已存在')
   if old:run('update who_groups set title=?,enabled=? where id=?',label,on,k)
   else:run('insert into who_groups(title,enabled) values(?,?)',label,on)
 elif action=='delete':
  old=one('select name from who_cards where id=?',k)
  require(old,'图牌不存在')
  label=old[0]
  run('delete from who_cards where id=?',k)
 elif action in ('save','import'):
  batch=d['items'] if action=='import' else [d]
  require(type(batch)==list and 1<=len(batch)<=100,'一次导入 1–100 张')
  for idx,item in enumerate(batch,1):
   k=item.get('id') if action=='save' else None
   old=one('select * from who_cards where id=?',k)
   require(not k or old,'图牌不存在')
   gid=item['gid']
   require(one('select 1 from who_groups where id=?',gid),'请选择有效分类')
   label=clean(item,'name',16)
   key=norm(label)
   require(key and not re.search('[<>]',label),'牌名无效')
   require(not one('select 1 from who_cards where normalized=? and id<>?',key,k or 0),f'第 {idx} 张牌名重复：{label}')
   image=old['image'] if old and 'image' not in item else who_image(item.get('image'))
   if old:run('update who_cards set gid=?,name=?,normalized=?,image=?,enabled=? where id=?',gid,label,key,image,on,k)
   else:run('insert into who_cards(gid,name,normalized,image,enabled) values(?,?,?,?,?)',gid,label,key,image,on)
  if action=='import':label=str(len(batch))+' 张'
 else:raise ValueError('未知图牌操作')
 run('update who_meta set rev=rev+1')
 log('身份牌 '+action,label,dev)
 return dict(ok=True,rev=rev+1)

def sync_who_cards(url,key,rev):
 # Stage chunks in the game process. Only the final chunk replaces live data.
 batch=[];size=0;index=0
 def send(last):
  payload=dict(token=key,whoChunk=dict(rev=rev,index=index,last=last,rows=batch))
  req=urllib.request.Request(url,json.dumps(payload,ensure_ascii=False).encode(),{'Content-Type':'application/json'})
  with urllib.request.urlopen(req,timeout=9) as resp:
   require(json.load(resp).get('ok'),'图牌同步失败')
 for row in run('select g.title,c.name,c.image from who_groups g join who_cards c on c.gid=g.id where g.enabled=1 and c.enabled=1 order by g.id,c.id'):
  n=len(json.dumps(tuple(row),ensure_ascii=False).encode())+2
  if size+n>600000:
   send(False)
   index+=1;batch=[];size=0
  batch.append(tuple(row));size+=n
 send(True)

def request(d):
 op=d['op'];now=int(time.time())
 if op=='relay_result':
  db.executemany('insert or ignore into relay_stats values(?,?,?,?,?,?,?,?,?,?)',
                 [(d['id'],d['ts'],*row) for row in d['players']])
  return {'ok':True}
 if op=='player_friends':return friendships(d)
 if op=='match_result':
  db.executemany('insert or ignore into match_stats(name,match_id,rounds,score,likes,hits,draw_hits) values(?,?,?,?,?,?,?)',
                 [(name,d['id'],d['rounds'],score,likes,hits,draw_hits) for name,score,likes,hits,draw_hits in d['players']])
  return {'ok':True}
 if op=='player_stats':
  return player_stats(d['name'])
 if op=='player_password':return change_password(d,now)
 if op in ('player_register','player_login'):
  result=player_login(d)
  run('delete from authdb.sessions where expires<=? or digest=?',now,d['previous'])
  run('insert into authdb.sessions values(?,?,?)',d['digest'],result['name'],now+86400)
  return result
 if op=='player_restore':
  row=one('select p.name,p.nickname,s.expires from authdb.sessions s join players p on p.name=s.name where s.digest=? and s.expires>? and p.disabled=0',d['digest'],now)
  return dict(row) if row else {'name':''}
 if op=='player_logout':
  run('delete from authdb.sessions where digest=?',d['digest'])
  return {'ok':True}
 if op=='player_rename':
  name=d['name']
  nickname=check_nickname(d.get('nickname'),name)
  require(run('update players set nickname=? where name=? and disabled=0',nickname,name).rowcount,'账号不可用')
  return dict(name=name,nickname=nickname)
 if op=='round':
  run('insert or ignore into rounds values(?,?,?)',d['pic'],d['word'],d['hit'])
  return {'ok':True}
 if op=='vote':
  run('insert or ignore into votes(pic,seat,w,tag,submitted) values(?,?,?,?,?)',d['pic'],d['seat'],d['word'],d['tag'],now)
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
 if op=='who_admin':return who_admin(d,dev)
 if op=='categories':
  return dict(rows=category_rows(),cats=cats)
 if op=='category_add':
  c=clean(d,'c',16)
  require(re.fullmatch(r'[一-鿿A-Za-z0-9]{2,16}',c) and c.lower()!='all','分类名需为 2–16 个汉字、字母或数字')
  require(c.casefold() not in {k.casefold() for k in cats},'分类名已存在')
  run('insert into extra_categories values(?)',c)
  log('新建分类',c,dev)
  cats.append(c)
  return dict(ok=True)
 if op=='category_state':
  game=d.get('game');c=d.get('c');enabled=d.get('enabled')
  require(game in ('draw','relay') and c in cats and type(enabled) is bool,'游戏或分类无效')
  require(one('select 1 from words where c=? and paused=0',c),'该分类暂无已发布的可用题目')
  if enabled:
   run('delete from category_off where game=? and c=?',game,c)
  else:
   require(one('select 1 from words where paused=0 and c<>? and c not in (select c from category_off where game=?)',c,game),'每款游戏至少保留一个可用分类')
   run('insert or ignore into category_off values(?,?)',game,c)
  log('启用分类' if enabled else '停用分类',game+'/'+c,dev)
  return dict(ok=True)
 if op=='logout':
  run('delete from devices where device=?',dev)
  return {'login':True}
 if op=='account_password':
  row=one('select name from players where name=?',d.get('name'))
  require(row,'账号不存在，请刷新')
  new=d.get('newPassword')
  require(isinstance(new,str) and 8<=len(new)<=128 and new.strip(),'新密码需为 8–128 个字符，不能全为空格')
  require(new==d.get('confirmPassword'),'两次输入的新密码不一致')
  replace_password(row['name'],new)
  log('重置玩家密码',row['name'],dev)
  return {'ok':True,'name':row['name']}
 if op=='account_state':
  row=one('select name,disabled from players where name=?',d['name'])
  require(row and type(d['disabled']) is bool and row['disabled']!=d['disabled'],'账号状态已变化，请刷新')
  run('update players set disabled=? where name=?',d['disabled'],row['name'])
  if d['disabled']:run('delete from authdb.sessions where name=?',row['name'])
  log('停用账号' if d['disabled'] else '恢复账号',row['name'],dev)
  return {'ok':True,'name':row['name']}
 if op=='vote_state':
  require(type(d['closed']) is bool,'状态无效')
  require(run('update votes set closed=? where pic=? and seat=? and w=? and closed!=?',d['closed'],d['pic'],d['seat'],d['w'],d['closed']).rowcount,'反馈已变化，请刷新')
  log('处理单条反馈' if d['closed'] else '重开反馈',d['w'],dev)
  return {'ok':True}
 if op=='list':
  tab=d.get('tab');q='%'+str(d.get('q',''))[:40]+'%'
  args=[q];page=max(0,min(500,int(d.get('page',0))))
  summary=[one('select count(*) from '+s)[0] for s in ['words where paused=0',"queue where status in ('待审','存疑')",'votes where closed=0','rounds','words where paused=1']]
  summary.append(one('select count(*) from players')[0])
  if tab in ('draw_stats','relay_stats','draw_matches','relay_matches'):
   relay=tab.startswith('relay')
   table='relay_stats' if relay else 'match_stats'
   fields=['art','guesses','correct','yes_votes','no_votes','art_votes','best'] if relay else ['rounds','score','likes','hits','draw_hits']
   summary=list(one('select count(distinct match_id),count(distinct name),'+','.join('coalesce(sum('+f+'),0)' for f in fields)+' from '+table))
   group=tab.endswith('stats')
   columns=('count(*) games,'+','.join('sum(s.'+f+') '+f for f in fields)) if group else 's.match_id,'+('s.ts,' if relay else '')+','.join('s.'+f for f in fields)
   sql='select s.name,p.nickname,'+columns+' from '+table+' s left join players p on p.name=s.name where (s.name like ? or p.nickname like ? or s.match_id like ?)'
   args=[q,q,q]
   if group:sql+=' group by s.name'
   order='games desc,s.name' if group else 's.rowid desc'
   total=one('select count(*) from ('+sql+')',*args)[0]
   return dict(summary=summary,rows=[dict(x) for x in run(sql+' order by '+order+' limit 20 offset ?',*args,page*20)],total=total)
  if tab=='players':
   sql='select name,nickname,created,last_login,disabled from players where (instr(lower(name),lower(?))>0 or instr(lower(nickname),lower(?))>0)'
   args=[q[1:-1]]*2
   order='last_login desc,name'
   if d.get('status') in ('启用','停用'):sql+=' and disabled=?';args.append(int(d['status']=='停用'))
  elif tab=='feedback':
   sql="""select v.pic,v.seat,v.w,v.tag,v.closed,v.submitted,a.c,a.h,a.t,a.paused
          from votes v left join words a using(w) where v.w like ?"""
   order='v.closed,v.submitted desc,v.rowid desc'
   if d.get('status') in ('已处理','未处理'):sql+=' and v.closed=?';args.append(int(d['status']=='已处理'))
   if d.get('tag') in tags:sql+=' and v.tag=?';args.append(d['tag'])
  elif tab=='queue':
   sql="select * from queue where (w like ? or src like ?)";args.append(q)
   order="status='待审' desc,status='存疑' desc,id desc"
   if d.get('status'):sql+=' and status=?';args.append(d['status'])
  else:
   sql="""select a.*,coalesce(v.n,0) n,coalesce(v.todo,0) todo,v.good,v.badcat,v.hard,v.easy,v.bad,r.games,r.hit from words a
   left join (select w,count(*) n,sum(closed=0) todo,sum(tag='好题') good,sum(tag='分类异常') badcat,sum(tag='太难') hard,sum(tag='太简单') easy,sum(tag='题目不好') bad from votes group by w) v using(w)
   left join (select w,count(*) games,sum(hit) hit from rounds group by w) r using(w) where a.w like ?"""
   order='todo desc,n desc,games desc,a.rowid'
   if d.get('status') in ('启用','停用'):sql+=' and paused=?';args.append(int(d['status']=='停用'))
  for k in ['c','t']:
   if tab!='players' and d.get(k):sql+=' and '+k+'=?';args.append(d[k])
  total=one('select count(*) from ('+sql+')',*args)[0]
  rows=[dict(r) for r in run(sql+' order by '+order+' limit 20 offset ?',*args,page*20)]
  if tab=='players':
   for row in rows:row.update(player_stats(row['name']))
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
  require(not any(norm(a[0])==norm(w) or (src and a[1]==src) for a in run("select w,src from queue where status not in ('驳回','已发布')")),'队列中已有此题或修改')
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
 init()
 key=(root.parent/'clipenv/local.key').read_text().strip()
 results={};last=0;send_bank=True;sent=0
 while True:
  try:
   rev=one('select rev from who_meta')[0]
   if sent!=rev:
    sync_who_cards('http://127.0.0.1:18781/desk-sync',key,rev)
    sent=rev
   # Keep individual admin pages within the authenticated channel's size limit.
   for ref,value in list(results.items()):
    if 'sprite' in value:
     body=json.dumps(dict(token=key,whoReply=ref,value=value),ensure_ascii=False).encode()
     req=urllib.request.Request('http://127.0.0.1:18781/desk-sync',body,{'Content-Type':'application/json'})
     with urllib.request.urlopen(req,timeout=9) as response:json.load(response)
     del results[ref]
   payload=dict(token=key,results=results,category_off=disabled_categories(),hidden=[r[0] for r in run('select w from words where paused=1')])
   if send_bank:payload['bank']=word_rows()
   req=urllib.request.Request('http://127.0.0.1:18781/desk-sync',json.dumps(payload,ensure_ascii=False).encode(),{'Content-Type':'application/json'})
   with urllib.request.urlopen(req,timeout=9) as resp:reply=json.load(resp)
   if reply.get('whoRev')!=sent:sent=0
   tasks=reply['tasks']
   send_bank=not reply.get('bankSize')
   if 'bank' in payload and reply.get('bankSize')!=len(payload['bank']):raise RuntimeError('bank mismatch')
   results={}
   for ref,d in tasks.items():
    try:
     with db:
      saved=one('select result from receipts where id=?',ref)
      result=json.loads(saved[0]) if saved else request(d)
      if not saved and (d['op']=='who_admin' and d.get('action')!='list' or d['op'] in ('pause','submit','review','resolve','account_state','account_password','vote_state','player_password','category_add','category_state') or
                        d['op']=='player_friends' and d['cmd'] in ('add','accept','remove')):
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
