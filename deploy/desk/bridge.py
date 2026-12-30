import hashlib,collections
from http.cookies import SimpleCookie
# Read-only game sandbox. An authenticated local worker drains the mailbox.
mail=threading.Condition()
pending={}
hidden=set()
alive=-100
reasons=['好题','分类异常','太难','太简单','题目不好']
def enqueue(body,wait=True):
 with mail:
  if len(pending)>=160 or (wait and time.monotonic()-alive>14):return {'error':'管理服务正在重连，请稍后再试'}
  ref=secrets.token_hex(12)
  box=[body,None,time.monotonic()]
  pending[ref]=box
  mail.notify_all()
  if not wait:return
  mail.wait_for(lambda:box[1] is not None,6)
  pending.pop(ref,None)
  return box[1] or {'error':'请求超时，请刷新核对'}

def sync(d):
 global alive,hidden
 token=str(d.get('token',''))
 require(secrets.compare_digest(hashlib.sha256(token.encode()).hexdigest(),'DIGEST'),'未连接')
 with mail:
  alive=time.monotonic()
  hidden=set(d['hidden'])
  sync_categories(d)
  for k,v in d.get('results',{}).items():
   if k in pending:pending.pop(k)[1]=v
  for k,box in list(pending.items()):
   if alive-box[2]>15:pending.pop(k,None)
  mail.notify_all()
  mail.wait_for(lambda:bool(pending),4)
  return {'tasks':{k:pending[k][0] for k in list(pending)[:20]}}

def feedback(d):
 with lock:
  r=rooms.get(d.get('code'))
  require(r and d.get('key') in r['players'],'请先进入房间')
  u=r['players'][d['key']]
  pic=d['picture'];tag=d['tag']
  require(tag in reasons,'无效评价')
  word=r.get('revealed',{}).get(pic)
  if pic==r.get('picture') and r['phase']=='show':word=r['word']
  require(word and pic in u.get('attended',[]),'仅可评价参与过且已揭晓的题目')
  payload=dict(op='vote',word=word,pic=pic,seat=u['order'],tag=tag)
 return enqueue(payload)

def manage(req,d):
 cookie=SimpleCookie(req.headers.get('Cookie',''))
 secret=cookie.get('__Host-desk')
 require(secret and re.fullmatch('[a-f0-9]{64}',secret.value),'请刷新页面')
 require(req.headers.get('Origin')=='https://blueme-game.duckdns.org','请求来源有误')
 require(d.get('op') in ('status','pair','logout','list','submit','review','resolve','pause','export','account_state','account_password','vote_state','categories','category_add','category_state','who_admin'),'无效操作')
 d['device']=hashlib.sha256(secret.value.encode()).hexdigest()
 result=enqueue(d)
 if result.get('ok') and (d['op']=='account_password' or (d['op']=='account_state' and d.get('disabled'))):
  with lock:
   revoke_sessions(result['name'])
 return result
