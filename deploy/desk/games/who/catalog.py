"""Read-only game cache. Only the authenticated local review worker can replace it."""
who_revision=0
who_stage={}
who_pool={}
who_sizes={}
who_decks=[]

def who_chunk(d):
 global who_revision
 with lock:
  rev=d['rev']
  if d['index']==0:who_stage.update(rev=rev,index=0,pool={})
  require(who_stage.get('rev')==rev and who_stage.get('index')==d['index'],'请重新同步图牌')
  pool=who_stage['pool']
  for title,name,image in d['rows']:
   pool.setdefault(title,[]).append((name,image))
  who_stage['index']+=1
  if d['last']:
   who_pool.clear()
   who_pool.update({k:v for k,v in pool.items() if len(v)>=8})
   who_decks[:]=who_pool
   who_sizes.clear()
   who_sizes.update({k:len(v) for k,v in who_pool.items()})
   who_revision=rev
   who_stage.clear()
 return {'ok':True}

def who_deal(names,rng):
 # Spread repeated visual hints across the board. Rooms own their immutable deal.
 buckets={}
 seen=set()
 for name in names:
  for row in who_pool[name]:
   if row[0] in seen:continue
   seen.add(row[0])
   buckets.setdefault(row[1],[]).append(row)
 for rows in buckets.values():rng.shuffle(rows)
 deal=[]
 while len(deal)<min(32,len(seen)):
  keys=list(buckets)
  rng.shuffle(keys)
  for k in keys:
   deal.append(buckets[k].pop())
   if not buckets[k]:del buckets[k]
   if len(deal)==32:break
 rng.shuffle(deal)
 return deal
