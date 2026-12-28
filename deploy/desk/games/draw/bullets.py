def add_bullet(room,name,text,commentary=False):
 now=time.monotonic()
 recent=[item for item in room.get('bullets',[]) if now-item[0]<8]
 room['bullet_seq']=room.get('bullet_seq',0)+1
 room['bullets']=recent[-23:]+[(now,room['bullet_seq'],name,text,commentary)]

def recent_bullets(room):
 now=time.monotonic()
 return [item[1:] for item in room.get('bullets',[]) if now-item[0]<8]

def send_bullet(room,player,d,now):
 require(d.get('a')=='phrase','弹幕仅支持固定短语')
 require(room['phase'] in ('think','play','show') and d.get('picture')==room['picture'],'该题已结束')
 require(now-player.get('talk',-10)>=2,'发送弹幕请间隔 2 秒')
 j=d['index']
 require(type(j)==int and 0<=j<len(phrases),'无效短语')
 player['talk']=now
 add_bullet(room,player['name'],phrases[j])
