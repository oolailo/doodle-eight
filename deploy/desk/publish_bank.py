"""Publish approved queue IDs during a maintenance window."""
import argparse,sqlite3,time
from pathlib import Path

def publish(db,ids,apply=False):
 db.execute('begin immediate')
 try:
  for key in ids:
   row=db.execute("select src,w,c,h,t from queue where id=? and status='通过'",(key,)).fetchone()
   if not row:raise ValueError(f'Queue ID {key} is not approved')
   old,w,c,h,t=row
   if old:
    if db.execute('update words set w=?,c=?,h=?,t=? where w=?',(w,c,h,t,old)).rowcount!=1:
     raise ValueError(f'Missing original for {key}')
   else:db.execute('insert into words(w,c,h,t) values(?,?,?,?)',(w,c,h,t))
   db.execute("update queue set status='已发布' where id=?",(key,))
   db.execute("insert into log(ts,action,word,who) values(?,?,?,?)",(int(time.time()),'发布',w,'operator'))
  for c, in db.execute('select distinct c from words'):
   for level in ('简单','普通','困难'):
    n=db.execute('select count(*) from words where c=? and t=? and paused=0',(c,level)).fetchone()[0]
    if n<12:raise ValueError(f'Insufficient active rows for {c} {level}')
  if apply:db.commit()
 finally:db.rollback()

if __name__=='__main__':
 parser=argparse.ArgumentParser()
 parser.add_argument('ids',type=int,nargs='+')
 parser.add_argument('--apply',action='store_true')
 args=parser.parse_args()
 with sqlite3.connect(Path('reviews.db').resolve().as_uri()+'?mode=rw',uri=True) as db:
  publish(db,args.ids,args.apply)
 print('Published' if args.apply else 'Validated only',len(args.ids))
