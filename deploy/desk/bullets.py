def add_bullet(room,name,text,commentary=False):
 now=time.monotonic()
 recent=[item for item in room.get('bullets',[]) if now-item[0]<8]
 room['bullet_seq']=room.get('bullet_seq',0)+1
 room['bullets']=recent[-23:]+[(now,room['bullet_seq'],name,text,commentary)]

def recent_bullets(room):
 now=time.monotonic()
 return [item[1:] for item in room.get('bullets',[]) if now-item[0]<8]

def send_bullet(room,player,d,now):
 import unicodedata
 require(room['phase'] in ('think','play','show') and d.get('picture')==room['picture'],'该题已结束')
 require(now-player.get('talk',-10)>=2,'发送弹幕请间隔 2 秒')
 if d['a']=='phrase':
  j=d['index']
  require(type(j)==int and 0<=j<len(phrases))
  text=phrases[j]
 else:
  text=' '.join(d['text'].split())
  require(0<len(text)<=40 and not any(unicodedata.category(c) in ('Cc','Cs') for c in text),'弹幕限 1–40 个字')
  if room['phase']!='show':
   def compact(s):
    return ''.join(c for c in unicodedata.normalize('NFKC',s).casefold() if c.isalnum())
   answer=compact(room['word'])
   require(not answer or answer not in compact(text),'弹幕中请勿透露答案，猜题请用答题框')
 player['talk']=now
 add_bullet(room,player['name'],text)
