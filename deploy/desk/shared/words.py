category_off={}

def sync_categories(d):
 global category_off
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
