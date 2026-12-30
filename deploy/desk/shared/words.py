def load_bank(rows,paused=()):
 # Build separately so malformed snapshots never replace a usable bank.
 groups={};levels=[{}, {}, {}];seen=set()
 for w,c,h,i in rows:
  require(w and c and h and w not in seen and type(i)==int and 0<=i<3,'题库数据异常')
  seen.add(w)
  groups.setdefault(c,{})[w]=h
  levels[i].setdefault(c,[]).append((c,w))
 require(groups and all(set(level)==set(groups) for level in levels),'题库缺少难度分组')
 catalog=who_catalog(groups,paused)
 with lock:
  who_install(catalog,paused)
  hints.clear();hints.update(groups)
  banks.clear();banks.update({c:list(words) for c,words in groups.items()})
  sizes.clear();sizes.update({c:len(words) for c,words in banks.items()})
  by_level[:]=levels

category_off={}

def sync_categories(d):
 global category_off
 if who_paused!=hidden:who_install(who_catalog(hints,hidden),hidden)
 category_off={k:set(v) for k,v in d.get('category_off',{}).items()}

def draw_categories():
 return [c for c in banks if c not in category_off.get('draw',())]

def refresh_categories(r):
 available=draw_categories()
 r['cats']=[c for c in r['cats'] if c in available] or available
 return available

def relay_categories():
 return [c for c in banks if c not in category_off.get('relay',())]

def sample_words(count,cats=None,difficulty=50):
 available=relay_categories()
 selected=available if cats is None else [c for c in available if c in cats]
 require(selected,'所选分类已停用，请重新设置题库')
 mix=weights(difficulty)
 rng=secrets.SystemRandom()
 # Round the shared difficulty mix to the number of books, then shuffle seats.
 amounts=[count*x//100 for x in mix]
 order=sorted(range(3),key=lambda i:(count*mix[i]%100,rng.random()),reverse=True)
 for i in order[:count-sum(amounts)]:amounts[i]+=1
 words=[]
 for level,n in enumerate(amounts):
  if not n:continue
  pool=list(dict.fromkeys(w for c in selected for _,w in by_level[level][c] if w not in hidden and w not in words))
  require(len(pool)>=n,'所选分类的可用题目不足，请增加分类或调整难度')
  words.extend(rng.sample(pool,n))
 rng.shuffle(words)
 return words
