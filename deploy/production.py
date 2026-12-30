"""Build a production deployment from the remote standable ref only."""
import argparse
import hashlib
import io
import json
from pathlib import Path
import re
import subprocess
import tarfile

ROOT = Path(__file__).resolve().parents[1]


def git(*args):
    return subprocess.check_output(['git', *args], cwd=ROOT)


def refs():
    rows = git('ls-remote', '--heads', 'origin', 'standable', 'backup').decode().splitlines()
    tips = {ref: sha for sha, ref in (line.split() for line in rows)}
    return tips['refs/heads/standable'], tips['refs/heads/backup']


def version_label(sequence):
    if type(sequence) is not int or not 0 <= sequence <= 99999:
        raise ValueError('版本序号必须是五位以内的非负整数，主版本升级需项目负责人确认')
    if sequence < 48:
        return f'V{sequence}'
    return f'V0.{sequence:05d}'


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--deploy', metavar='SSH_HOST')
    parser.add_argument('--identity', type=Path)
    args = parser.parse_args()
    sha, backup = refs()
    if not all(re.fullmatch('[a-f0-9]{40}', ref) for ref in (sha, backup)):
        raise SystemExit('Invalid remote refs')
    git('fetch', '--no-tags', 'origin', 'standable', 'backup')
    git('merge-base', '--is-ancestor', backup, sha)
    release = git('show', sha + ':deploy/release.json')
    reviewer = git('show', sha + ':deploy/desk/reviewer.py')
    data = json.loads(release)
    compile(data['game'], 'game.py', 'exec')
    compile(reviewer, 'reviewer.py', 'exec')
    version = version_label(data['version'])
    print(f'{version} standable={sha} backup={backup}', flush=True)
    if not args.deploy:
        return
    if not re.fullmatch(r'[a-zA-Z0-9][a-zA-Z0-9_.@-]*', args.deploy):
        parser.error('Invalid SSH host')
    ssh = ['ssh', '-o', 'BatchMode=yes', '-o', 'StrictHostKeyChecking=yes']
    if args.identity:
        ssh.extend(['-i', str(args.identity.expanduser())])
    hashes = hashlib.sha256(release).hexdigest(), hashlib.sha256(reviewer).hexdigest()
    header = f'sha,backup={sha!r},{backup!r}\nrelease_hash,review_hash={hashes!r}\n'
    payload = io.BytesIO()
    with tarfile.open(fileobj=payload, mode='w') as archive:
        for name, raw in [('release.json', release), ('reviewer.git', reviewer),
                          ('activate.py', (header + ACTIVATE).encode())]:
            info = tarfile.TarInfo(name)
            info.size, info.mode = len(raw), 0o600
            archive.addfile(info, io.BytesIO(raw))
    if refs() != (sha, backup):
        raise SystemExit('Remote refs changed during preparation')
    command = (f'umask 077; dir=$(mktemp -d /root/doodle-{version}-{sha[:7]}-XXXXXX) '
               '&& cd "$dir" && pwd && tar xf - && python3 -B activate.py')
    subprocess.run([*ssh, args.deploy, command], input=payload.getvalue(), check=True)


ACTIVATE = r"""
if not __debug__:raise RuntimeError('Deployment requires Python assertions')
import sys,os,sqlite3,json,shutil,hashlib,time,subprocess as sp,fcntl,urllib.request as u,secrets
from pathlib import Path as P
sys.path.insert(0,'/opt/doodlebox')
import manage as m
r=m.root=P('/srv/doodlebox/1');m.port=18781;m.unit='doodlebox-1.service'
lock=(r/'lock').open('a');fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
w=P('/var/lib/sentinelx/review');old=w/'reviewer.py'
raw=P('reviewer.git').read_bytes()
assert hashlib.sha256(raw).hexdigest()==review_hash
assert hashlib.sha256(P('release.json').read_bytes()).hexdigest()==release_hash
data=json.loads(P('release.json').read_bytes())
compile(data['game'],'game.py','exec');compile(raw,'reviewer.py','exec')
state=json.loads((r/'state').read_text());prev=state['versions'][0]
if prev==sha:
 print('Already deployed',sha);sys.exit(0)
assert prev==backup and (r/'current').resolve().name==prev
shutil.copy(old,'reviewer.prev');shutil.copy(r/'state','state.prev')
src=sqlite3.connect('file:'+str(w/'reviews.db')+'?mode=ro',uri=True)
dst=sqlite3.connect('before.db');src.backup(dst)
assert dst.execute('pragma integrity_check').fetchone()==('ok',)
print('backup OK',[(t,dst.execute('select count(*) from '+t).fetchone()[0]) for t in ('players','votes','rounds','words','match_stats')]);dst.close()
# One-time import of the existing server-side alias file. Never seed words from code.
assert src.execute('select count(*) from words').fetchone()[0]>0
with sqlite3.connect(w/'reviews.db') as migration:
 if not migration.execute("select 1 from sqlite_master where type='table' and name='word_aliases'").fetchone():
  aliases=json.loads((w/'aliases.json').read_text())
  assert aliases and all(isinstance(a,str) and a for a in aliases)
  migration.execute('begin immediate')
  migration.execute('create table word_aliases(alias text primary key)')
  migration.executemany('insert into word_aliases values(?)',[(a,) for a in aliases])
 assert migration.execute('select count(*) from word_aliases').fetchone()[0]>0
migration.close()
if data['version']>=56:
 assert src.execute('select count(*) from who_cards').fetchone()[0]>0,'Restore the identity cards before deployment'
os.umask(0o022);m.prepare(data,sha)
def worker(file):
 sp.run(['install','-o','sentinelx','-g','sentinelx','-m','600',file,str(old)],check=True)
 sp.run(['systemctl','restart','doodle-review'],check=True)
 time.sleep(1)
 sp.run(['systemctl','is-active','doodle-review'],check=True)
try:
 sp.run(['systemctl','stop','doodle-review'],check=True)
 assert m.begin(sha)
 worker('reviewer.git')
 assert src.execute('select count(*) from players where nickname is null').fetchone()[0]==0
 assert src.execute('select count(hits), count(draw_hits) from match_stats').fetchone()
 assert (r/'current/game.py').read_text()==data['game']
 req=u.Request('http://127.0.0.1:18781/desk',b'{"op":"status"}',{'Content-Type':'application/json','Origin':'https://blueme-game.duckdns.org','Cookie':'__Host-desk='+secrets.token_hex(32)})
 assert json.load(u.urlopen(req,timeout=9)).get('login')
 assert src.execute('select count(*) from friendships').fetchone()
 expected=src.execute('select count(*) from words').fetchone()[0]
 payload=dict(token=(w.parent/'clipenv/local.key').read_text().strip(),bankProbe=True)
 probe=u.Request('http://127.0.0.1:18781/desk-sync',json.dumps(payload).encode(),{'Content-Type':'application/json'})
 status=json.load(u.urlopen(probe,timeout=9))
 assert status['bankSize']==expected
 if data['version']>=56:
  card_count=src.execute('select coalesce(sum(n),0) from (select count(*) n from who_cards c join who_groups g on c.gid=g.id where c.enabled=1 and g.enabled=1 group by g.id having count(*)>=8)').fetchone()[0]
  assert status.get('whoSize')==card_count and status.get('whoRev')==src.execute('select rev from who_meta').fetchone()[0]
  print('identity cards loaded',card_count)
 print('database bank loaded',expected)
 assert b'playerPanel(chooseGame)' in u.urlopen('http://127.0.0.1:18781/').read()
 assert u.urlopen('http://127.0.0.1:18781/?game=draw').read()==data['html'].encode()
 state['versions']=[sha]+state['versions'][:3]
 (r/'save').write_text(json.dumps(state));(r/'save').replace(r/'state')
 print(sha,'deployed')
except:
 m.begin(prev);worker('reviewer.prev')
 raise
"""

if __name__ == '__main__':
    main()
