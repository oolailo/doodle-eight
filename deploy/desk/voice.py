import struct,base64,socket
voice_peers={}
def readframe(f):
 a,b=f.read(2)
 if a not in (129,130,136,137,138) or not b&128:raise ValueError()
 n=b&127
 if n==126:n=struct.unpack('!H',f.read(2))[0]
 if n>640 or b&127==127 or (a>=136 and n>125):raise ValueError()
 mask=f.read(4);data=f.read(n)
 if len(data)!=n:raise ValueError()
 return a,bytes(v^mask[i%4] for i,v in enumerate(data))
class Peer:
 def __init__(self,s):
  self.sock=s;self.guard=threading.Lock();self.spoke=-100;self.joined=time.monotonic()
 def send(self,b,op=130):
  if not self.guard.acquire(False):return
  try:
   n=len(b)
   self.sock.sendall(bytes([op,n]) + b if n<126 else struct.pack('!BBH',op,126,n)+b)
  except OSError:self.close()
  finally:self.guard.release()
 def close(self):
  try:self.sock.shutdown(socket.SHUT_RDWR)
  except OSError:pass
def voice(req):
 req.close_connection=True
 h=req.headers;ws=h.get('Sec-WebSocket-Key','')
 if h.get('Origin')!='https://blueme-game.duckdns.org' or h.get('Upgrade','').lower()!='websocket' or h.get('Sec-WebSocket-Version')!='13' or not re.fullmatch('[a-zA-Z0-9+/]{22}==',ws):
  return req.send_error(403)
 p=Peer(req.connection);ident=None
 try:
  accept=base64.b64encode(hashlib.sha1((ws+'258EAFA5-E914-47DA-95CA-C5AB0DC85B11').encode()).digest()).decode()
  req.send_response(101);req.send_header('Upgrade','websocket');req.send_header('Connection','Upgrade');req.send_header('Sec-WebSocket-Accept',accept);req.end_headers()
  op,b=readframe(req.rfile)
  if op!=129:return
  d=json.loads(b);code=d['code'];key=d['key'];ident=(code,key)
  with lock:
   room=rooms[code];player=room['players'][key]
   if len(voice_peers)>=48 and ident not in voice_peers:return
   old=voice_peers.get(ident);voice_peers[ident]=p
  if old:old.close()
  p.send(b'joined',129)
  last=time.monotonic();budget=5
  while True:
   op,b=readframe(req.rfile)
   if op==136:break
   now=time.monotonic();budget=min(6,budget+(now-last)*17)-1;last=now
   if budget<0:break
   if op==137:p.send(b,138);continue
   if op!=130 or len(b) not in (1,640):break
   with lock:
    if rooms.get(code) is not room or room['players'].get(key) is not player or voice_peers.get(ident) is not p or now-player['seen']>30:break
    if len(b)==1:continue
    others=[q for (c,k),q in voice_peers.items() if c==code and k!=key and k in room['players']]
    if sum(now-q.spoke<.32 for q in others)>=2:continue
    p.spoke=now;frame=bytes([player['seat']])+b
   for q in others:q.send(frame)
 except (OSError,ValueError,TypeError,KeyError,IndexError,struct.error):pass
 finally:
  with lock:
   if ident and isinstance(ident[0],str) and isinstance(ident[1],str) and voice_peers.get(ident) is p:voice_peers.pop(ident,None)
  p.close()
