"""One-time V55 card import. Does not start services or write a seed to disk."""
import argparse,base64,json,subprocess,sys
from pathlib import Path

ROOT=Path(__file__).resolve().parents[2]
OLD='33907b9f008d94ea50efcdaabd5843246f9e1b57'
def old(name):
 return subprocess.check_output(['git','show',OLD+':deploy/desk/games/who/'+name],cwd=ROOT)

def generate(words):
 js=old('art.js')+b'\n'+old('decks.js')
 def node(code):
  return json.loads(subprocess.check_output(['node','-'],input=js+b'\n'+code.encode()))
 fixed=node('console.log(JSON.stringify(decks))')
 ns={'WHO_NAMES':[[n for img,n in deck] for deck in fixed]}
 exec(compile(old('catalog.py'),'catalog.py','exec'),ns)
 groups={}
 for w,c,h in words:groups.setdefault(c,{})[w]=h
 sizes,extra=ns['who_catalog'](groups)
 sprite=base64.b64encode(old('everface.png')).decode()
 labels=[card for deck in extra.values() for card in deck]
 icons=node('const entries='+json.dumps(labels)+';console.log(JSON.stringify(entries.map(([n,i])=>motifs.find(([,r])=>r.test(n))?.[0]||i)))')
 by_name={w:icon for (w,_),icon in zip(labels,icons)}
 def image(img):
  if img.startswith('<svg'):
   svg=img.replace('<svg ', '<svg xmlns="http://www.w3.org/2000/svg" ',1)
   return 'data:image/svg+xml;base64,'+base64.b64encode(svg.encode()).decode()
  if img.startswith('<i '):
   import re
   x,y=re.search(r'background-position:([\d.]+)% ([\d.]+)%',img).groups()
   return 'sprite:'+x+':'+y+':'+sprite
  assert '<' not in img
  return img
 rows=[]
 for i,title in enumerate(sizes):
  if i<len(fixed):rows.extend([title,n,image(img)] for img,n in fixed[i])
  rows.extend([title,n,by_name[n]] for n,_ in extra.get(title,[]))
 assert len(rows)==len(set(r[1] for r in rows))==3000 and len(sizes)==25
 return rows

REMOTE="""
import sqlite3,json,hashlib,os,time,unicodedata,tempfile,tarfile,subprocess
from pathlib import Path
os.umask(0o077)
os.chdir('/var/lib/sentinelx/review')
db=sqlite3.connect('file:reviews.db?mode='+('rw' if apply else 'ro'),uri=True)
if not apply:
 tmp=sqlite3.connect(':memory:');db.backup(tmp);db.close();db=tmp
q=db.execute
def backup():
 with tempfile.TemporaryDirectory() as td:
  p=Path(td)/(time.strftime('%Y%m%d-%H',time.gmtime())+'.db')
  out=sqlite3.connect(p);db.backup(out)
  out.execute('pragma journal_mode=DELETE')
  for t in ('devices','receipts'):out.execute('delete from '+t)
  out.commit();out.execute('vacuum')
  assert out.execute('pragma integrity_check').fetchone()==('ok',)
  out.close()
  ck=p.with_suffix('.sha256');ck.write_text(hashlib.sha256(p.read_bytes()).hexdigest())
  archive=Path(td)/'db.tar.xz'
  with tarfile.open(archive,'w:xz') as f:
   for file in (p,ck):f.add(file,arcname=file.name)
  cms=Path('snapshots')/('who-'+str(time.time_ns())+'.cms')
  subprocess.run(['openssl','cms','-encrypt','-binary','-aes-256-gcm','-outform','PEM','-in',str(archive),'-out',str(cms),'backup.crt'],check=True)
  print('Snapshot',cms,cms.stat().st_size)
if q("select 1 from sqlite_master where name='who_cards'").fetchone():
 raise SystemExit('Card table already exists. Refusing to overwrite.')
if apply:
 assert Path('/srv/doodlebox/1/current').resolve().name==old_sha
 backup()
with db:
 q('begin immediate')
 assert q("select w,c,h from words where paused=0 order by rowid").fetchall()==list(map(tuple,source))
 for command in schema.split(';'):
  if command.strip():q(command)
 ids={}
 for title,name,img in rows:
  if title not in ids:ids[title]=q('insert into who_groups(title) values(?)',(title,)).lastrowid
  norm=''.join(x for x in unicodedata.normalize('NFKC',name).casefold() if x.isalnum())
  assert norm and img
  q('insert into who_cards(gid,name,normalized,image) values(?,?,?,?)',(ids[title],name,norm,img))
 actual=q('select g.title,c.name,c.image from who_cards c join who_groups g on g.id=c.gid order by c.id').fetchall()
 assert len(ids)==25 and len(actual)==3000 and actual==list(map(tuple,rows))
 assert q('pragma integrity_check').fetchone()==('ok',)
 print('Verified',len(ids),len(actual),'cards including',sum(i.startswith(('sprite:','data:')) for _,_,i in actual),'illustrations')
if apply:backup()
print('Imported' if apply else 'Dry run only')
"""
if __name__=='__main__':
 parser=argparse.ArgumentParser()
 parser.add_argument('host');parser.add_argument('--identity',required=True);parser.add_argument('--apply',action='store_true')
 args=parser.parse_args()
 ssh=['ssh','-o','BatchMode=yes','-o','StrictHostKeyChecking=yes','-i',args.identity,'--',args.host,'python3 -']
 source=json.loads(subprocess.check_output(ssh,input=b"""import sqlite3,json
db=sqlite3.connect('file:/var/lib/sentinelx/review/reviews.db?mode=ro',uri=True)
print(json.dumps(db.execute('select w,c,h from words where paused=0 order by rowid').fetchall()))
"""))
 schema=Path(__file__).with_name('reviewer.py').read_text(encoding='utf8')
 schema=schema[schema.index('CREATE TABLE IF NOT EXISTS who_groups'):schema.index('INSERT OR IGNORE INTO who_meta VALUES(1,1);')+len('INSERT OR IGNORE INTO who_meta VALUES(1,1);')]
 data=dict(source=source,rows=generate(source),schema=schema,old_sha=OLD,apply=args.apply)
 script='import json;globals().update(json.loads('+repr(json.dumps(data,ensure_ascii=False))+'))\n'+REMOTE
 subprocess.run(ssh,input=script.encode(),check=True)
