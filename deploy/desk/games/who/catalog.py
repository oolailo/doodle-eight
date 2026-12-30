"""Build an in-memory identity-card catalogue from approved shared bank entries.
Packaged illustrations have stable indices. Database rows never enter the build.
"""
WHO_LIMIT=3000
WHO_FIXED=['动物','美食','日用品','家居百宝','动漫冒险','数字','交通工具','运动','经典人物','天空太空','游乐设施']
# Only concrete topics are used. Limits are soft targets; unused slots can be redistributed.
WHO_GROUPS={
 '动物':(245,'哺乳类🐾 宠物🐕 鸟类🐦 水域生物🐟 爬行两栖🐊 小型生物🐞 史前动物🦕'),
 '美食':(315,'中式菜肴🍲 异国风味🍕 日常餐食🍱 特色餐食🍛 米面主食🍜 风味小吃🥟 食材调味🧂'),
 '日用品':(148,'日常用品🧺 随身用品👜 洗护用品🧴 儿童用品🍼 宠物用品🐾 工具器材🔧'),
 '家居百宝':(131,'厨房相关🍳 家居陈设🛋 家庭用品🏠'),
 '交通工具':(98,'专用车辆🚒 交通工具🚅 空中相关✈ 船舶🚢 陆上工具🚗'),
 '运动':(94,'体育用品🏅 户外项目🏃 水上项目🏊 球类⚽ 田径🏃 竞技运动🏆'),
 '职业':(200,'专业技术🛠 公共服务👮 医疗健康🩺 文体相关🎤 日常服务👩 职业身份💼 校园角色🎓'),
 '果蔬食材':(119,'水果🍐 蔬菜🥬 其他食材🍄'),
 '饮品零食':(114,'零食点心🍪 饮品甜点🍹'),
 '自然植物':(155,'植物相关🌱 山川地貌🏔 自然景观🏞 自然现象🌈 天气变化🌦'),
 '城市名胜':(132,'国内名胜🏯 海外景点🗽 地标景点🏛 城市场所🏢 建筑相关🏘 街头景物🚦'),
 '玩具游戏':(98,'玩具🧸 童年游戏🪁 娱乐用品🎲 休闲用品🏕 游戏活动🎮'),
 '服饰配件':(108,'特色穿着👘 衣着👕 装饰搭配👒'),
 '科技电器':(122,'家用电器🔌 数码与家电📷 电子设备💻 科技器材🔭 机械设备⚙'),
 '音乐美术':(88,'文艺用品🎻 美术相关🎨 音乐相关🎵 民俗文化🪭'),
 '校园实验':(96,'文具用品✏ 实验用品🧪 校园物件🎒 校园场所🏫 学科图示📐'),
 '身体健康':(82,'身体部位🖐 医疗相关🩺 人体特征👀'),
 '节日节气':(70,'岁时节庆🏮 节庆物件🎊 时令变化🍂'),
 '田园乡村':(46,'乡间景物🌾'),
 '出行装备':(58,'出行用品🧳 出行设施🚏 汽车部件🛞')
}
who_decks=list(WHO_FIXED)
who_sizes={k:len(v) for k,v in zip(WHO_FIXED,WHO_NAMES)}
who_extra={}
who_covers={}
who_paused=frozenset()

def who_catalog(groups,paused=()):
 import collections,hashlib,unicodedata
 def key(w):
  return unicodedata.normalize('NFKC',w).casefold().strip()
 def rank(w):
  return hashlib.sha256(w.encode()).digest()
 seen={key(w) for deck in WHO_NAMES for w in deck}
 lookup={}
 for name,(_,tags) in WHO_GROUPS.items():
  for tag in tags.split():
   lookup[tag[:-1]]=(name,tag[-1])
 bins=collections.defaultdict(lambda:collections.defaultdict(list))
 for cat,entries in groups.items():
  for w,h in sorted(entries.items()):
   if w in paused or h not in lookup or not 1<len(w)<=6 or not w.isalnum() or w.isdigit():continue
   k=key(w)
   if k in seen:continue
   seen.add(k)
   name,icon=lookup[h]
   bins[name][h].append((w,icon))
 def weave(lists):
  live=[iter(x) for x in lists]
  while live:
   for it in live[:]:
    item=next(it,None)
    if item is None:live.remove(it)
    else:yield item
 extra={}
 spare=[]
 for name,(limit,tags) in WHO_GROUPS.items():
  parts=bins[name]
  cards=list(weave([sorted(parts[h],key=lambda x:rank(x[0])) for h in sorted(parts)]))
  if name not in WHO_FIXED and len(cards)<32:continue
  extra[name]=cards[:limit]
  spare.append([(name,c) for c in cards[limit:]])
 remaining=WHO_LIMIT-sum(map(len,WHO_NAMES))-sum(map(len,extra.values()))
 if remaining<0:
  for _ in range(-remaining):
   extra[max(extra,key=lambda n:len(extra[n]))].pop()
 else:
  for _,(name,c) in zip(range(remaining),weave(spare)):extra[name].append(c)
 sizes={n:len(v) for n,v in zip(WHO_FIXED,WHO_NAMES)}
 for n,v in extra.items():sizes[n]=sizes.get(n,0)+len(v)
 return sizes,extra

def who_install(catalog,paused=()):
 global who_paused
 who_paused=frozenset(paused)
 sizes,extra=catalog
 who_sizes.clear();who_sizes.update(sizes)
 who_decks[:]=sizes
 who_extra.clear();who_extra.update(extra)
 who_covers.clear()
 for name in who_decks[len(WHO_FIXED):]:
  who_covers[name]=WHO_GROUPS[name][1].split()[0][-1]

def who_deal(name,rng):
 # Sample subgroups in rotation, preserving the original sprite indices.
 fixed=who_sizes[name]-len(who_extra.get(name,()))
 slots={}
 if fixed:slots['art']=list(range(fixed))
 for i,(_,icon) in enumerate(who_extra.get(name,())):
  slots.setdefault(icon,[]).append(fixed+i)
 for items in slots.values():rng.shuffle(items)
 layout=[]
 while len(layout)<min(32,who_sizes[name]):
  order=list(slots)
  rng.shuffle(order)
  for k in order:
   layout.append(slots[k].pop())
   if not slots[k]:del slots[k]
   if len(layout)==32:break
 # Freeze the selected names for this game, even if the shared bank refreshes.
 layout.sort()
 return layout,{i:who_extra[name][i-fixed] for i in layout if i>=fixed}
