#!/bin/bash
set -euo pipefail
cd /
umask 022
[[ $EUID == 0 && -x /usr/bin/python3 && -x /usr/bin/curl ]] || exit 1
for f in /srv/doodlebox /opt/doodlebox /usr/local/bin/appctl /etc/systemd/system/doodlebox* /etc/systemd/system/doodle12.service;do
 if [[ -e $f || -L $f ]];then echo "Already exists: $f";exit 1;fi
done
/usr/bin/python3 -I -c "import socket;socket.socket().bind(('',18781))"
mkdir -p /opt/doodlebox/jail/{usr/bin,usr/lib,usr/lib64,lib64,lib,dev,proc,sys,tmp,run,project,etc} /srv/doodlebox
cd /opt/doodlebox
cat >'manage.py' <<'DOODLEEND'
import sys,os,json,subprocess as sp,re,fcntl,time,shutil,http.client,tempfile,hashlib
from pathlib import Path as P
import socket
S=P('/srv/doodlebox')
def service(action):
 return sp.run(['/usr/bin/systemctl',action,unit],stdout=sp.DEVNULL,timeout=22).returncode==0
def health():
 try:
  c=http.client.HTTPConnection('127.0.0.1',port,timeout=1)
  try:
   c.request('GET','/health');r=c.getresponse();data=r.read(16)
   if r.status==200 and data in (b'busy',b'ready'):return data.decode()
  finally:c.close()
 except Exception:pass
 return 'down'
def fetch(repo,sha):
 # No redirects or tokens. Drop privileges before fetching.
 path=f'oolailo/{repo}/{sha}/deploy/release.json'
 for url in ['https://raw.githubusercontent.com/'+path,f'https://api.github.com/repos/oolailo/{repo}/contents/deploy/release.json?ref={sha}']:
  try:
   with tempfile.TemporaryFile() as out:
    sp.run(['/usr/bin/curl','-q','-fsS','--max-time','12','--max-filesize','524288','-H','Accept: application/vnd.github.raw+json',url],user=65534,group=65534,extra_groups=[],stdout=out,check=True,timeout=15)
    out.seek(0);d=json.loads(out.read(524289))
    if out.tell()<=524288 and isinstance(d,dict) and isinstance(d.get('html'),str):return d
  except Exception:continue
 raise ValueError('GitHub release unavailable')
def prepare(d,sha):
 html=d['html']
 if not html.strip():raise ValueError('empty page')
 code=d.get('game') if d.get('type','python')=='python' else None
 if d.get('type')=='static':code=P('/opt/doodlebox/static.py').read_text()
 if not isinstance(code,str) or not code.strip():raise ValueError('bad template')
 tmp=root/'stage'
 if tmp.exists():shutil.rmtree(tmp)
 tmp.mkdir(mode=0o755)
 for name,v in [('game.py',code),('index.html',html)]:
  if len(v.encode())>524288:raise ValueError('file too large')
  (tmp/name).write_text(v)
 dest=root/sha
 if dest.exists():shutil.rmtree(tmp)
 else:tmp.rename(dest)
def begin(sha):
 link=root/'switch';link.unlink(missing_ok=True)
 link.symlink_to(sha);link.replace(root/'current')
 if service('restart'):
  for i in range(18):
   time.sleep(.3)
   if health()=='ready' and service('is-active'):return True
 service('stop');return False
def op(line):
 global root,unit,port
 m=re.fullmatch(r'(deploy|restart|rollback|status|logs|stop) ([1-6])(?: ([a-z0-9-]{1,48}) ([a-f0-9]{40}))?',line)
 if not m:raise ValueError('invalid arguments')
 action,num,repo,sha=m.groups()
 if (action=='deploy')!=bool(repo):raise ValueError('deploy SLOT REPO SHA')
 port=18780+int(num);unit='doodlebox-'+num+'.service';root=S/num
 root.mkdir(exist_ok=True)
 lock=(root/'lock').open('a');fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
 state=root/'state'
 db=json.loads(state.read_text()) if state.exists() else {}
 versions=db.get('versions',[])
 if action=='status':return str((port,db,health()))
 if action=='logs':
  return sp.check_output(['/usr/bin/journalctl','-u',unit,'--no-pager','-n','18','-o','short-iso'],timeout=5)[-4096:].decode(errors='replace')
 if not versions and action!='deploy':raise ValueError('empty slot')
 if action=='deploy':
  if not (repo=='doodle-eight' if num=='1' else repo.startswith('game-')) or repo!=db.get('repo',repo):raise ValueError('repo not allowed')
  if versions and sha==versions[0]:return 'unchanged '+health()
  prepare(json.loads(P('/opt/doodlebox/first.json').read_text()) if num=='1' and sha=='a65cac4ca011b8b4a4055a75d06f867c5d2018ed' else fetch(repo,sha),sha)
 elif action=='rollback':
  if len(versions)<2:raise ValueError('no previous version')
  sha=versions[1]
 elif action=='restart':sha=versions[0]
 active=service('is-active')
 if not active and action!='stop':
  with socket.socket() as sock:sock.bind(('',port))
 # Block new rounds while checking existing games.
 drain=root/'drain'
 drain.touch()
 try:
  if active and health()!='ready':return 'busy or unhealthy; retry later'
  if action=='stop':return 'stopped' if service('stop') and service('disable') else 'stop failed'
  if not begin(sha):
   if versions and begin(versions[0]):return 'new version failed; rolled back'
   raise ValueError('startup failed; check logs')
  history=([sha]+[x for x in versions if x!=sha])[:4]
  tmp=root/'save'
  tmp.write_text(json.dumps(dict(repo=repo or db['repo'],versions=history)));tmp.replace(state)
  if not service('enable'):return 'running; enable failed'
  return f'OK {port} {sha}'
 finally:
  drain.unlink(missing_ok=True)
  keep=json.loads(state.read_text())['versions'] if state.exists() else []
  for p in root.iterdir():
   if re.fullmatch('[a-f0-9]{40}',p.name) and p.name not in keep:shutil.rmtree(p)
if __name__=='__main__':
 os.umask(0o022)
 try:
  with socket.socket(fileno=os.dup(0)) as sock:
   import signal;signal.alarm(5)
   line=sys.stdin.buffer.readline(160).decode('ascii')
   if not line.endswith('\n'):raise ValueError('missing newline')
   signal.alarm(0);print(op(line.strip()))
 except Exception as e:print('ERROR',str(e)[:200])
DOODLEEND
cat >'static.py' <<'DOODLEEND'
import sys
from pathlib import Path
from http.server import BaseHTTPRequestHandler,ThreadingHTTPServer
page=Path('index.html').read_bytes()
class Web(BaseHTTPRequestHandler):
 def log_message(self,*args):pass
 def do_GET(self):
  status=self.path=='/health'
  body=b'ready' if status else page
  self.send_response(200);self.send_header('Content-Type','text/plain' if status else 'text/html;charset=utf-8');self.send_header('Content-Length',str(len(body)));self.end_headers();self.wfile.write(body)
ThreadingHTTPServer(('',int(sys.argv[1])),Web).serve_forever()
DOODLEEND
cat >'appctl' <<'DOODLEEND'
#!/usr/bin/python3 -I
import socket,sys
with socket.socket(socket.AF_UNIX) as s:
 s.settimeout(100)
 s.connect('/run/doodlebox.sock')
 s.sendall((' '.join(sys.argv[1:])+'\n').encode())
 print(s.makefile().read().strip())
DOODLEEND
cat >'first.json' <<'DOODLEEND'
{"version":5,"type":"static","html":"<p>Restore the database and deploy the current release.</p>"}
DOODLEEND
cat >'doodlebox-control.socket' <<'DOODLEEND'
[Unit]
Description=Local game deployment requests
[Socket]
ListenStream=/run/doodlebox.sock
Accept=yes
SocketGroup=root
SocketMode=0660
MaxConnections=3
[Install]
WantedBy=sockets.target
DOODLEEND
cat >'doodlebox-control@.service' <<'DOODLEEND'
[Unit]
Description=Process a local game deployment
[Service]
ExecStart=/usr/bin/python3 -IB /opt/doodlebox/manage.py
StandardInput=socket
StandardOutput=socket
StandardError=journal
RuntimeMaxSec=95
PrivateTmp=yes
ProtectHome=yes
NoNewPrivileges=yes
MemoryMax=96M
DOODLEEND
cat >'doodlebox.slice' <<'DOODLEEND'
[Unit]
Description=Game project limits
[Slice]
CPUQuota=120%
MemoryMax=768M
TasksMax=320
DOODLEEND
cat >'doodlebox@.service' <<'DOODLEEND'
[Unit]
Description=Game slot %i
After=network.target
StartLimitIntervalSec=60
StartLimitBurst=10
[Service]
Slice=doodlebox.slice
DynamicUser=yes
RootDirectory=/opt/doodlebox/jail
MountAPIVFS=yes
BindReadOnlyPaths=/usr/bin /usr/lib -/usr/lib64 -/lib64 /lib /srv/doodlebox/%i:/project
WorkingDirectory=/project/current
ExecStart=/usr/bin/python3 -IB /project/current/game.py 1878%i
Restart=on-failure
RestartSec=4
TimeoutStopSec=5
PrivateDevices=yes
ProtectSystem=strict
ProtectHome=yes
ProtectProc=invisible
ProtectKernelTunables=yes
ProtectKernelModules=yes
ProtectControlGroups=yes
NoNewPrivileges=yes
CapabilityBoundingSet=
RestrictSUIDSGID=yes
RestrictNamespaces=yes
RestrictAddressFamilies=AF_INET
SystemCallFilter=~connect io_uring_setup io_uring_enter io_uring_register
SocketBindDeny=any
SocketBindAllow=ipv4:tcp:1878%i
TemporaryFileSystem=/tmp:size=16M,mode=1777
MemoryMax=192M
CPUQuota=70%
TasksMax=80
LogRateLimitIntervalSec=30s
LogRateLimitBurst=40
[Install]
WantedBy=multi-user.target
DOODLEEND

install -m755 appctl /usr/local/bin/appctl
for i in {1..6};do sed "s/%i/$i/g" doodlebox@.service >"/etc/systemd/system/doodlebox-$i.service";done
install -m644 doodlebox-control.socket doodlebox-control@.service doodlebox.slice /etc/systemd/system/
if command -v restorecon >/dev/null;then restorecon /usr/local/bin/appctl /etc/systemd/system/doodlebox*;fi
systemctl daemon-reload
systemctl enable --now doodlebox-control.socket
/usr/local/bin/appctl deploy 1 doodle-eight a65cac4ca011b8b4a4055a75d06f867c5d2018ed
sleep 1
if curl --noproxy '*' -fsS --max-time 3 http://127.0.0.1:18781/health | grep -qxE 'ready|busy';then
 echo 'DoodleBox OK - 18781'
else
 journalctl -u doodlebox-1 -n 8 --no-pager
 exit 1
fi
