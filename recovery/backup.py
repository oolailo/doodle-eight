import os,time,sqlite3,hashlib,tempfile,datetime,sys,shutil,fcntl
from pathlib import Path
os.umask(0o077)
root=Path(__file__).resolve().parent
folder=root/'snapshots'
folder.mkdir(exist_ok=True,mode=0o700)
tables='words votes rounds queue log'.split()
def verify(p):
 with sqlite3.connect(p.as_uri()+'?mode=ro',uri=True) as db:
  if db.execute('pragma integrity_check').fetchall()!=[('ok',)]:raise ValueError('integrity')
  counts={k:db.execute('select count(*) from '+k).fetchone()[0] for k in tables}
  if not counts['words']:raise ValueError('empty bank')
 return counts
def digest(p):
 with p.open('rb') as f:return hashlib.file_digest(f,'sha256').hexdigest()
def restore(p,out):
 if digest(p)!=p.with_suffix('.sha256').read_text().strip():raise ValueError('checksum')
 with out.open('xb') as dest,p.open('rb') as src:shutil.copyfileobj(src,dest)
 return verify(out)
def backup():
 stamp=datetime.datetime.now(datetime.timezone.utc).strftime('%Y%m%d-%H')
 p=folder/(stamp+'.db')
 with tempfile.TemporaryDirectory(dir=folder) as td:
  tmp=Path(td)/'data.db'
  with sqlite3.connect((root/'reviews.db').as_uri()+'?mode=ro',uri=True) as src,sqlite3.connect(tmp) as dest:
   src.backup(dest,pages=128)
   dest.execute('pragma journal_mode=DELETE')
   dest.execute('pragma secure_delete=ON')
   for t in ('devices','receipts'):dest.execute('delete from '+t)
   dest.commit()
   dest.execute('vacuum')
  counts=verify(tmp)
  tmp.with_suffix('.sha256').write_text(digest(tmp))
  if restore(tmp,Path(td)/'test.db')!=counts:raise ValueError('restore')
  tmp.replace(p)
  tmp.with_suffix('.sha256').replace(p.with_suffix('.sha256'))
  print(stamp,'UTC restore OK',counts,flush=True)
 files=sorted(folder.glob('????????-??.db'),reverse=True)
 keep=set(files[:48])
 daily={}
 for f in files:daily[f.name[:8]]=f
 keep.update(list(daily.values())[:30])
 for f in files:
  if f not in keep:
   f.unlink()
   f.with_suffix('.sha256').unlink(missing_ok=True)
if __name__=='__main__':
 if len(sys.argv)==4 and sys.argv[1]=='restore':
  print(restore(Path(sys.argv[2]).resolve(),Path(sys.argv[3]).resolve()))
 elif sys.argv[1:]==['run']:
  lock=open(folder/'lock','w')
  fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
  while True:
   try:backup();time.sleep(3600-time.time()%3600)
   except Exception as e:print(time.time(),type(e).__name__,flush=True);time.sleep(300)
 else:sys.exit('run | restore snapshot.db NEW.db')
