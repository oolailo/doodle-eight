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

def sample_words(count):
 # Same catalogue and live moderation exclusions as draw.
 pool=list(dict.fromkeys(w for c,group in banks.items() if c not in category_off.get('relay',()) for w in group if w not in hidden))
 require(len(pool)>=count,'可用题目不足')
 return secrets.SystemRandom().sample(pool,count)
