DEFAULT_AI_CUTOFF=60
def ai_window(r,t):
 return r['phase']=='play' and r['until']-t>r['ai_cutoff']

def process_vision(d,t,local):
 if d.get('job'):
  for r in rooms.values():
   if r.get('local',False)!=local or r.get('job')!=d['job']:continue
   r['job']=None
   r['notice']=''
   if r['phase']!='play' or not ai_window(r,t) or not r['bot'] or r['bot']['solved']:break
   if r['rev']!=r['job_rev']:
    r['seen_guess']=None;break
   raw=d.get('answer','')
   s=parse_ai(raw,r,t)
   if not s:
    retry_ai(r,t,'未收到结果' if not raw else '重新核对线索')
    break
   stable=s==r['seen_guess']
   r['seen_guess']=s
   if not stable and t-r['last_guess']<min(15,r['duration']*.4) and r['until']-t>r['ai_cutoff']+6:
    r['notice']='再看一眼'
    r['stamp']=None
    break
   r['seen_guess']=None
   r['last_guess']=t
   r['attempts'].append(s)
   r['errors']=0
   guess(r,r['bot'],s,t)
   break
  return {}
 for r in sorted(rooms.values(),key=lambda x:x.get('next_ai',0)):
  if r.get('local',False)!=local or not r['bot'] or r['phase']!='play' or r['bot']['solved'] or not r['lines'] or t-r['last']>12:continue
  if not ai_window(r,t):continue
  if r.get('job'):
   if t-r['issued']<30:continue
   retry_ai(r,t,'等待超时');continue
  if t<r['next_ai']:continue
  cat=r['category'];n=len(r['word'])
  hint=hints[cat][r['word']] if t>=r['hint_at'] else ''
  stamp=(r['rev'],r['total'],hint)
  pool=choices(cat,n,hint,r['attempts'])
  clue=(hint or '自由手绘')+'。看箭头、颜色、动作及图形组合。'
  if r['attempts']:clue+='排除已猜错的'+ '、'.join(r['attempts'])+'。'
  if pool:clue+='只选最符合图画的一个原词：'+'、'.join(pool)+'。'
  clue+='严格核对字数，必须正好'+str(n)+'个字，不要解释'
  r.update(job=secrets.token_hex(16),job_rev=r['rev'],stamp=stamp,issued=t,next_ai=t+5,notice='正在看画',allowed={w.casefold() for w in pool})
  if local:
   return dict(job=r['job'],lines=[v for line in r['lines'] for v in line],category=cat,hint=hint,length=n,tried=r['attempts'][:])
  return dict(job=r['job'],lines=[v for line in r['lines'] for v in line],category=cat,hint=clue,length=n)
 return {}
