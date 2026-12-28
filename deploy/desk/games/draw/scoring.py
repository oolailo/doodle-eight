def guess(r,me,s,t):
 p=r['players'];i=r['turn']
 if ''.join(s.split()).casefold()==r['word'].casefold():
  artist=list(p.values())[i]
  artist['score']+=1
  if not r['win']:artist['draw_hits']+=1
  guests=list(p.values())+([r['bot']] if r['bot'] else [])
  me['solved']=len(guests)-sum(bool(u['solved']) for u in guests)
  me['score']+=me['solved']
  if me is not r['bot']:
   me['guessPoints']+=me['solved']
   me['hits']+=1
  # Only seated humans count. A later AI answer cannot award the bonus twice.
  if me is not r['bot'] and not r.get('all_bonus') and all(j==i or u['solved'] for j,u in enumerate(p.values())):
   r['all_bonus']=len(p)//2
   artist['score']+=r['all_bonus']
  if not r['win']:r['until']=min(r['until'],t+30)
  r['win']+=('、' if r['win'] else '')+me['name']
  s='✅ 猜中了！+'+str(me['solved'])
  if all(j==i or u['solved'] for j,u in enumerate(guests)):r.update(phase='show',until=t+r['reveal'])
 r['chat']=(r['chat']+[[me['name'],s]])[-16:]
 if me['solved']:
  if me is r['bot']:quip(r,'win')
  elif t-r['began']<min(15,r['duration']*.24):quip(r,'fast')
  if r['bot'] and not r['bot']['solved'] and not ai_window(r,t) and all(j==i or u['solved'] for j,u in enumerate(p.values())):
   r.update(phase='show',until=t+r['reveal'])
 else:
  r['wrong']+=1
  if me is r['bot'] and len(r['attempts'])>=2:quip(r,'miss')
  elif r['wrong']>=4:quip(r,'chaos')
