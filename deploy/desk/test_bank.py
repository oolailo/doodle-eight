def sample_rows():
 return [(f'样例{j}{i}{n:03d}',c,'测试提示',i)
         for j,c in enumerate(('成语','食物')) for i in range(3) for n in range(120)]

def test_restore():
 import sys,types,tempfile,shutil,runpy,json
 from pathlib import Path
 from publish_bank import publish
 if sys.platform=='win32':sys.modules.setdefault('fcntl',types.ModuleType('fcntl'))
 base=Path(__file__).resolve().parent
 with tempfile.TemporaryDirectory() as folder:
  root=Path(folder)
  shutil.copy(base/'reviewer.py',root)
  w=runpy.run_path(str(root/'reviewer.py'))
  db=w['db']
  try:
   try:w['init']()
   except RuntimeError:pass
   else:raise AssertionError('empty database should fail')
   with db:
    db.executemany('insert into words(w,c,h,t) values(?,?,?,?)',[(a,b,c,w['levels'][i]) for a,b,c,i in sample_rows()])
    db.execute("insert into queue(id,src,w,c,h,t,status) values(1,'','样例补充','成语','测试提示','普通','通过')")
   publish(db,[1])
   assert len(w['word_rows']())==720
   publish(db,[1],True)
   w['init']();w['init']()
   rows=w['word_rows']()
   assert len(rows)==721 and not db.execute("select 1 from queue where status='通过'").fetchone()
   data=json.loads((base.parent/'release.json').read_text(encoding='utf8'))
   (root/'game.py').write_text(data['game'],encoding='utf8')
   (root/'index.html').write_text(data['html'],encoding='utf8')
   game=runpy.run_path(str(root/'game.py'))
   assert not game['banks']
   game['load_bank'](rows)
   assert sum(game['sizes'].values())==721
   assert len(game['sample_words'](12))==12
   print('PASS database-only initialization and publication')
  finally:db.close()
if __name__=='__main__':test_restore()
