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
{"version":5,"game":"import json,time,secrets,threading,sys,os,random\nfrom http.server import BaseHTTPRequestHandler,ThreadingHTTPServer\nfrom pathlib import Path\npage=Path(__file__).with_name('index.html').read_bytes()\nbanks={\"成语\":[\"画蛇添足\",\"守株待兔\",\"掩耳盗铃\",\"井底之蛙\",\"对牛弹琴\",\"鸡飞狗跳\",\"盲人摸象\",\"狼吞虎咽\",\"刻舟求剑\",\"亡羊补牢\",\"画龙点睛\",\"叶公好龙\",\"拔苗助长\",\"狐假虎威\",\"鱼跃龙门\",\"惊弓之鸟\",\"闻鸡起舞\",\"一箭双雕\",\"指鹿为马\",\"东张西望\",\"手舞足蹈\",\"捧腹大笑\",\"目瞪口呆\",\"眉开眼笑\",\"火上浇油\",\"如鱼得水\",\"龙飞凤舞\",\"鹤立鸡群\",\"七上八下\",\"半途而废\",\"水中捞月\",\"雪中送炭\",\"杯弓蛇影\",\"张牙舞爪\",\"愚公移山\",\"开门见山\",\"走马观花\",\"破镜重圆\",\"望梅止渴\",\"水滴石穿\",\"三头六臂\",\"骑虎难下\",\"鸦雀无声\",\"自相矛盾\",\"人山人海\",\"九牛一毛\",\"一石二鸟\",\"五体投地\",\"乘风破浪\",\"打草惊蛇\",\"一目十行\",\"一手遮天\",\"一刀两断\",\"一毛不拔\",\"一心二用\",\"两面三刀\",\"三长两短\",\"四脚朝天\",\"五颜六色\",\"六神无主\",\"八仙过海\",\"十全十美\",\"百发百中\",\"千军万马\",\"万箭穿心\",\"千钧一发\",\"千里迢迢\",\"水落石出\",\"水火不容\",\"水到渠成\",\"狗急跳墙\",\"虎头蛇尾\",\"牛头马面\",\"马到成功\",\"蛇鼠一窝\",\"鸡犬升天\",\"龙争虎斗\",\"羊入虎口\",\"守口如瓶\",\"顺手牵羊\",\"愁眉苦脸\",\"挤眉弄眼\",\"大摇大摆\",\"抓耳挠腮\",\"抱头鼠窜\",\"昂首挺胸\",\"眉飞色舞\",\"左拥右抱\",\"头重脚轻\",\"泪流满面\",\"风吹草动\",\"风雨交加\",\"电闪雷鸣\",\"海底捞针\",\"冰天雪地\",\"钻木取火\",\"飞蛾扑火\",\"锦上添花\",\"破釜沉舟\",\"负荆请罪\"],\"食物\":[\"火锅\",\"烤鸭\",\"水饺\",\"包子\",\"馒头\",\"油条\",\"豆浆\",\"鸡蛋灌饼\",\"煎饼果子\",\"麻花\",\"汤圆\",\"粽子\",\"月饼\",\"春卷\",\"炒饭\",\"拉面\",\"炸酱面\",\"螺蛳粉\",\"麻辣烫\",\"臭豆腐\",\"烤串\",\"红烧肉\",\"糖葫芦\",\"棉花糖\",\"爆米花\",\"薯片\",\"薯条\",\"汉堡\",\"炸鸡\",\"披萨\",\"热狗\",\"三明治\",\"牛排\",\"意大利面\",\"寿司\",\"饭团\",\"蛋糕\",\"甜甜圈\",\"巧克力\",\"冰淇淋\",\"奶茶\",\"咖啡\",\"可乐\",\"布丁\",\"蛋挞\",\"方便面\",\"烤红薯\",\"小笼包\",\"酸奶\",\"果冻\",\"麻婆豆腐\",\"宫保鸡丁\",\"番茄炒蛋\",\"鱼香肉丝\",\"酸菜鱼\",\"烤鱼\",\"叫花鸡\",\"糖醋排骨\",\"清蒸鲈鱼\",\"小鸡炖蘑菇\",\"烤冷面\",\"肉夹馍\",\"凉皮\",\"章鱼小丸子\",\"关东煮\",\"煎饺\",\"生煎包\",\"烧卖\",\"肠粉\",\"叉烧包\",\"皮蛋瘦肉粥\",\"白米饭\",\"牛肉面\",\"热干面\",\"炒河粉\",\"馄饨\",\"米线\",\"烤馕\",\"花卷\",\"葱油饼\",\"甜筒\",\"泡芙\",\"纸杯蛋糕\",\"马卡龙\",\"曲奇饼干\",\"蛋黄酥\",\"布朗尼\",\"双皮奶\",\"杨枝甘露\",\"刨冰\",\"鸡翅\",\"荷包蛋\",\"牛角包\",\"培根\",\"香肠\",\"芝士\",\"鸡米花\",\"橙汁\",\"柠檬水\",\"椰奶\"],\"动物\":[\"大熊猫\",\"长颈鹿\",\"老虎\",\"狮子\",\"斑马\",\"大象\",\"猴子\",\"狐狸\",\"兔子\",\"袋鼠\",\"考拉\",\"骆驼\",\"松鼠\",\"刺猬\",\"河马\",\"犀牛\",\"北极熊\",\"奶牛\",\"山羊\",\"梅花鹿\",\"哈士奇\",\"仓鼠\",\"龙虾\",\"乌龟\",\"蜗牛\",\"青蛙\",\"蝌蚪\",\"鳄鱼\",\"眼镜蛇\",\"恐龙\",\"鲸鱼\",\"海豚\",\"鲨鱼\",\"章鱼\",\"水母\",\"螃蟹\",\"海星\",\"海马\",\"金鱼\",\"企鹅\",\"孔雀\",\"鸵鸟\",\"猫头鹰\",\"啄木鸟\",\"蝙蝠\",\"蝴蝶\",\"蜜蜂\",\"蚂蚁\",\"蜘蛛\",\"瓢虫\",\"狒狒\",\"黑猩猩\",\"金丝猴\",\"浣熊\",\"小熊猫\",\"水獭\",\"野猪\",\"山猫\",\"豹子\",\"狼\",\"驴\",\"绵羊\",\"野牛\",\"牦牛\",\"羚羊\",\"树懒\",\"食蚁兽\",\"穿山甲\",\"水豚\",\"豪猪\",\"公鸡\",\"鸭子\",\"天鹅\",\"鹦鹉\",\"鸽子\",\"麻雀\",\"老鹰\",\"火烈鸟\",\"燕子\",\"喜鹊\",\"海豹\",\"海狮\",\"海象\",\"河豚\",\"小丑鱼\",\"海龟\",\"乌贼\",\"鳗鱼\",\"魔鬼鱼\",\"鲤鱼\",\"蚊子\",\"苍蝇\",\"蟑螂\",\"螳螂\",\"蜻蜓\",\"蚱蜢\",\"毛毛虫\",\"蚕\",\"蜈蚣\",\"蝎子\"],\"果蔬\":[\"西瓜\",\"苹果\",\"香蕉\",\"菠萝\",\"草莓\",\"葡萄\",\"橙子\",\"柠檬\",\"猕猴桃\",\"芒果\",\"榴莲\",\"火龙果\",\"樱桃\",\"桃子\",\"梨\",\"蓝莓\",\"椰子\",\"荔枝\",\"石榴\",\"哈密瓜\",\"柚子\",\"牛油果\",\"山竹\",\"柿子\",\"甘蔗\",\"黄瓜\",\"番茄\",\"茄子\",\"胡萝卜\",\"土豆\",\"洋葱\",\"大蒜\",\"生姜\",\"辣椒\",\"南瓜\",\"冬瓜\",\"苦瓜\",\"丝瓜\",\"白菜\",\"西兰花\",\"莲藕\",\"蘑菇\",\"玉米\",\"豌豆\",\"竹笋\",\"花生\",\"绿豆\",\"秋葵\",\"菠菜\",\"芹菜\",\"莲雾\",\"黑莓\",\"桑葚\",\"杨梅\",\"山楂\",\"枇杷\",\"无花果\",\"百香果\",\"木瓜\",\"龙眼\",\"酸枣\",\"香瓜\",\"杏\",\"李子\",\"杨桃\",\"西梅\",\"蔓越莓\",\"释迦果\",\"人参果\",\"红毛丹\",\"冬枣\",\"蛇皮果\",\"黄桃\",\"油桃\",\"橘子\",\"沙棘\",\"金桔\",\"青柠\",\"雪莲果\",\"橄榄\",\"紫甘蓝\",\"生菜\",\"油菜\",\"油麦菜\",\"莴笋\",\"香菜\",\"韭菜\",\"大葱\",\"小葱\",\"香椿\",\"山药\",\"芋头\",\"红薯\",\"紫薯\",\"花菜\",\"金针菇\",\"香菇\",\"杏鲍菇\",\"木耳\",\"豆芽\"],\"日用品\":[\"雨伞\",\"牙刷\",\"牙膏\",\"毛巾\",\"梳子\",\"镜子\",\"肥皂\",\"水杯\",\"筷子\",\"勺子\",\"叉子\",\"菜刀\",\"砧板\",\"平底锅\",\"砂锅\",\"围裙\",\"暖水壶\",\"奶瓶\",\"眼镜\",\"手表\",\"钱包\",\"钥匙\",\"拖鞋\",\"袜子\",\"手套\",\"围巾\",\"帽子\",\"口罩\",\"背包\",\"行李箱\",\"衣架\",\"剪刀\",\"针线\",\"手电筒\",\"闹钟\",\"枕头\",\"被子\",\"沙发\",\"摇椅\",\"书架\",\"台灯\",\"扫帚\",\"拖把\",\"垃圾桶\",\"马桶\",\"浴缸\",\"花洒\",\"香水\",\"口红\",\"指甲刀\",\"肥皂盒\",\"浴巾\",\"浴帽\",\"牙签\",\"漱口杯\",\"洗发水\",\"沐浴露\",\"洗衣液\",\"洗脸盆\",\"搓澡巾\",\"水桶\",\"簸箕\",\"晾衣架\",\"夹子\",\"衣柜\",\"床头柜\",\"床垫\",\"蚊帐\",\"窗帘\",\"地毯\",\"扇子\",\"蜡烛\",\"火柴\",\"打火机\",\"螺丝刀\",\"锤子\",\"钳子\",\"卷尺\",\"胶带\",\"螺丝钉\",\"铅笔\",\"圆珠笔\",\"毛笔\",\"橡皮擦\",\"卷笔刀\",\"文具盒\",\"订书机\",\"回形针\",\"胶水\",\"笔记本\",\"碗\",\"盘子\",\"茶壶\",\"酒杯\",\"玻璃瓶\",\"保温杯\",\"开瓶器\",\"削皮刀\",\"擀面杖\",\"漏勺\"],\"动作\":[\"刷牙\",\"洗脸\",\"洗头发\",\"洗澡\",\"吹头发\",\"梳头\",\"发呆\",\"打喷嚏\",\"打哈欠\",\"打呼噜\",\"做鬼脸\",\"眨眼睛\",\"吐舌头\",\"鼓掌\",\"招手\",\"鞠躬\",\"握手\",\"拥抱\",\"牵手\",\"敬礼\",\"拍照\",\"自拍\",\"化妆\",\"刮胡子\",\"系鞋带\",\"穿衣服\",\"晒衣服\",\"洗碗\",\"拖地\",\"浇花\",\"扫地\",\"做饭\",\"切菜\",\"包饺子\",\"吹泡泡\",\"放风筝\",\"堆雪人\",\"打雪仗\",\"吃西瓜\",\"喝奶茶\",\"看书\",\"写字\",\"画画\",\"唱歌\",\"跳舞\",\"弹钢琴\",\"敲鼓\",\"吹蜡烛\",\"拆快递\",\"挤地铁\",\"伸懒腰\",\"翘二郎腿\",\"咬指甲\",\"挖鼻孔\",\"揉眼睛\",\"皱眉头\",\"点头\",\"摇头\",\"耸肩\",\"捂耳朵\",\"打电话\",\"发短信\",\"敲键盘\",\"玩手机\",\"刷卡\",\"扫码\",\"拍视频\",\"戴耳机\",\"看电视\",\"听音乐\",\"敲门\",\"开窗\",\"关灯\",\"爬楼梯\",\"推车\",\"搬家\",\"搭帐篷\",\"铲雪\",\"捡垃圾\",\"擦玻璃\",\"烧水\",\"倒茶\",\"剥香蕉\",\"吃面条\",\"啃玉米\",\"洗菜\",\"煎鸡蛋\",\"切蛋糕\",\"吹气球\",\"吃火锅\",\"遛狗\",\"喂猫\",\"骑马\",\"放牛\",\"挖土\",\"种树\",\"摘苹果\",\"折纸\",\"织毛衣\",\"变魔术\"],\"运动\":[\"足球\",\"篮球\",\"排球\",\"乒乓球\",\"羽毛球\",\"网球\",\"棒球\",\"台球\",\"保龄球\",\"高尔夫球\",\"橄榄球\",\"冰球\",\"铅球\",\"铁饼\",\"标枪\",\"跳绳\",\"跳远\",\"跳高\",\"撑杆跳\",\"跨栏\",\"接力赛\",\"马拉松\",\"拔河\",\"举重\",\"拳击\",\"摔跤\",\"击剑\",\"射箭\",\"攀岩\",\"爬山\",\"滑雪\",\"滑冰\",\"滑板\",\"轮滑\",\"冲浪\",\"游泳\",\"跳水\",\"潜水\",\"划船\",\"赛龙舟\",\"赛马\",\"骑自行车\",\"跳伞\",\"蹦极\",\"瑜伽\",\"太极拳\",\"俯卧撑\",\"仰卧起坐\",\"倒立\",\"滑翔伞\",\"跳马\",\"体操\",\"吊环\",\"双杠\",\"单杠\",\"平衡木\",\"艺术体操\",\"蹦床运动\",\"花样滑冰\",\"速度滑冰\",\"自由泳\",\"蛙泳\",\"仰泳\",\"蝶泳\",\"花样游泳\",\"水球\",\"帆板\",\"皮划艇\",\"水上摩托\",\"滑水\",\"跆拳道\",\"空手道\",\"柔道\",\"射飞镖\",\"散打\",\"泰拳\",\"相扑\",\"练武术\",\"双截棍\",\"射击\",\"沙滩排球\",\"曲棍球\",\"手球\",\"壁球\",\"垒球\",\"毽球\",\"飞盘\",\"踢毽子\",\"跳皮筋\",\"呼啦圈\",\"瑜伽球\",\"哑铃\",\"杠铃\",\"跑步机\",\"跑道\",\"起跑线\",\"终点线\",\"接力棒\",\"奖牌\",\"奖杯\"],\"交通\":[\"自行车\",\"三轮车\",\"摩托车\",\"电动车\",\"公交车\",\"出租车\",\"校车\",\"救护车\",\"消防车\",\"警车\",\"卡车\",\"拖拉机\",\"挖掘机\",\"推土机\",\"起重机\",\"水泥搅拌车\",\"洒水车\",\"垃圾车\",\"房车\",\"跑车\",\"赛车\",\"购物车\",\"婴儿车\",\"独轮车\",\"马车\",\"火车\",\"地铁\",\"高铁\",\"缆车\",\"过山车\",\"热气球\",\"直升机\",\"飞机\",\"火箭\",\"飞碟\",\"潜水艇\",\"帆船\",\"游轮\",\"快艇\",\"海盗船\",\"轮胎\",\"方向盘\",\"安全带\",\"头盔\",\"红绿灯\",\"斑马线\",\"加油站\",\"隧道\",\"立交桥\",\"停车场\",\"救生艇\",\"竹筏\",\"皮艇\",\"轮渡\",\"货轮\",\"航空母舰\",\"破冰船\",\"渔船\",\"灯塔\",\"码头\",\"机场\",\"候机厅\",\"登机牌\",\"停机坪\",\"降落伞包\",\"滑翔机\",\"喷气式飞机\",\"飞艇\",\"航天飞机\",\"空间站\",\"高速公路\",\"盘山公路\",\"人行天桥\",\"环岛\",\"收费站\",\"公交站\",\"火车站\",\"地下通道\",\"铁轨\",\"铁路道口\",\"后视镜\",\"雨刷器\",\"油门\",\"刹车\",\"车灯\",\"车牌\",\"喇叭\",\"安全气囊\",\"车钥匙\",\"导航仪\",\"救援拖车\",\"压路机\",\"铲车\",\"叉车\",\"货运列车\",\"面包车\",\"越野车\",\"双层巴士\",\"巡逻车\",\"电动滑板车\"],\"自然\":[\"太阳\",\"月亮\",\"星星\",\"流星\",\"彩虹\",\"白云\",\"闪电\",\"龙卷风\",\"雪花\",\"雨滴\",\"冰雹\",\"雾\",\"日出\",\"日落\",\"极光\",\"日食\",\"火山\",\"地震\",\"瀑布\",\"沙漠\",\"绿洲\",\"海浪\",\"沙滩\",\"海岛\",\"山洞\",\"冰山\",\"河流\",\"湖泊\",\"森林\",\"草原\",\"竹子\",\"松树\",\"柳树\",\"椰子树\",\"枫叶\",\"四叶草\",\"仙人掌\",\"向日葵\",\"玫瑰花\",\"荷花\",\"蒲公英\",\"樱花\",\"梅花\",\"牵牛花\",\"郁金香\",\"树桩\",\"鸟窝\",\"蜘蛛网\",\"贝壳\",\"珊瑚\",\"彩云\",\"朝霞\",\"晚霞\",\"北斗七星\",\"银河\",\"彗星\",\"月食\",\"星座\",\"满月\",\"弯月\",\"台风\",\"沙尘暴\",\"小雨\",\"暴风雪\",\"露珠\",\"霜\",\"冰柱\",\"龙吸水\",\"海啸\",\"洪水\",\"峡谷\",\"山峰\",\"丘陵\",\"雪山\",\"盆地\",\"悬崖\",\"平原\",\"海岸线\",\"岩浆\",\"温泉\",\"橡树\",\"白桦树\",\"银杏树\",\"苹果树\",\"香蕉树\",\"树根\",\"年轮\",\"树枝\",\"绿叶\",\"松果\",\"桃花\",\"菊花\",\"兰花\",\"百合花\",\"牡丹花\",\"满天星\",\"水仙花\",\"油菜花\",\"薰衣草\",\"芦苇\"],\"职业\":[\"医生\",\"护士\",\"牙医\",\"兽医\",\"厨师\",\"服务员\",\"外卖员\",\"快递员\",\"理发师\",\"化妆师\",\"摄影师\",\"画家\",\"设计师\",\"程序员\",\"老师\",\"校长\",\"学生\",\"警察\",\"消防员\",\"飞行员\",\"宇航员\",\"船长\",\"司机\",\"交警\",\"农民\",\"渔夫\",\"园丁\",\"木匠\",\"电工\",\"建筑工人\",\"清洁工\",\"邮递员\",\"收银员\",\"保安\",\"裁判\",\"足球运动员\",\"拳击手\",\"舞蹈家\",\"歌手\",\"演员\",\"主持人\",\"记者\",\"导游\",\"魔术师\",\"小丑\",\"驯兽师\",\"侦探\",\"法官\",\"科学家\",\"面包师\",\"消防队长\",\"地铁司机\",\"乘务员\",\"空姐\",\"水手\",\"潜水员\",\"救生员\",\"守门员\",\"篮球运动员\",\"滑雪教练\",\"钢琴家\",\"小提琴家\",\"指挥家\",\"鼓手\",\"吉他手\",\"导演\",\"编剧\",\"作家\",\"播音员\",\"模特\",\"矿工\",\"焊工\",\"泥瓦匠\",\"水管工\",\"搬运工\",\"修车工\",\"裁缝\",\"鞋匠\",\"锁匠\",\"铁匠\",\"药剂师\",\"心理医生\",\"麻醉师\",\"外科医生\",\"助产士\",\"按摩师\",\"营养师\",\"护工\",\"健身教练\",\"瑜伽老师\",\"律师\",\"会计\",\"银行柜员\",\"图书管理员\",\"花店老板\",\"咖啡师\",\"调酒师\",\"牧羊人\",\"养蜂人\",\"考古学家\"],\"科技家电\":[\"望远镜\",\"机器人\",\"电风扇\",\"手机\",\"电脑\",\"鼠标\",\"键盘\",\"显示器\",\"平板电脑\",\"打印机\",\"耳机\",\"音箱\",\"麦克风\",\"照相机\",\"摄像机\",\"投影仪\",\"电视机\",\"遥控器\",\"充电宝\",\"充电器\",\"插座\",\"电池\",\"电灯泡\",\"电饭锅\",\"电磁炉\",\"微波炉\",\"烤箱\",\"冰箱\",\"洗衣机\",\"吹风机\",\"空调\",\"吸尘器\",\"扫地机器人\",\"榨汁机\",\"咖啡机\",\"饮水机\",\"热水器\",\"加湿器\",\"电梯\",\"无人机\",\"卫星\",\"雷达\",\"显微镜\",\"收音机\",\"游戏机\",\"路由器\",\"计算器\",\"电子秤\",\"电动牙刷\",\"智能手表\",\"电磁铁\",\"激光笔\",\"计算机芯片\",\"电路板\",\"显卡\",\"内存条\",\"硬盘\",\"光盘\",\"优盘\",\"数据线\",\"投影幕布\",\"电子书阅读器\",\"智能音箱\",\"扫描仪\",\"摄像头\",\"对讲机\",\"电话机\",\"传真机\",\"录音机\",\"唱片机\",\"烘干机\",\"洗碗机\",\"空气炸锅\",\"电热水壶\",\"电压力锅\",\"豆浆机\",\"面包机\",\"电饼铛\",\"抽油烟机\",\"酸奶机\",\"电暖器\",\"电热毯\",\"电熨斗\",\"挂烫机\",\"除湿机\",\"空气净化器\",\"电动剃须刀\",\"按摩椅\",\"电子门锁\",\"可视门铃\",\"太阳能板\",\"风力发电机\",\"充电桩\",\"太空舱\",\"月球车\",\"机械臂\",\"碎纸机\",\"潜望镜\",\"电子显微镜\",\"虚拟现实眼镜\"],\"休闲娱乐\":[\"摩天轮\",\"降落伞\",\"金字塔\",\"独角兽\",\"抓娃娃\",\"钓鱼\",\"打篮球\",\"太阳镜\",\"圣诞树\",\"雪人\",\"孔雀开屏\",\"打伞\",\"旋转木马\",\"游乐园\",\"动物园\",\"水族馆\",\"电影院\",\"马戏团\",\"滑梯\",\"秋千\",\"跷跷板\",\"蹦床\",\"碰碰车\",\"木偶\",\"气球\",\"积木\",\"拼图\",\"魔方\",\"风车\",\"纸飞机\",\"泡泡机\",\"弹弓\",\"陀螺\",\"风筝\",\"木马\",\"帐篷\",\"篝火\",\"烧烤\",\"野餐\",\"露营\",\"烟花\",\"灯笼\",\"鞭炮\",\"舞狮\",\"舞龙\",\"面具\",\"礼物\",\"生日派对\",\"捉迷藏\",\"老鹰捉小鸡\",\"象棋\",\"围棋\",\"五子棋\",\"跳棋\",\"扑克牌\",\"麻将\",\"骰子\",\"大富翁\",\"飞行棋\",\"多米诺骨牌\",\"拼豆\",\"拼装模型\",\"橡皮泥\",\"水彩笔\",\"调色盘\",\"画板\",\"画架\",\"万花筒\",\"水枪\",\"遥控车\",\"手风琴\",\"萨克斯\",\"口琴\",\"二胡\",\"古筝\",\"长笛\",\"竖琴\",\"架子鼓\",\"小号\",\"木鱼\",\"演唱会\",\"音乐节\",\"舞台\",\"聚光灯\",\"红地毯\",\"电影票\",\"海洋馆\",\"鬼屋\",\"迷宫\",\"水上乐园\",\"跳房子\",\"踢罐子\",\"丢手绢\",\"搭纸牌\",\"捏雪团\",\"猜灯谜\",\"套圈\",\"打地鼠\",\"密室逃脱\",\"放烟花\"]}\nsizes={k:len(v) for k,v in banks.items()}\ndef draw(r,n):\n pool=[(k,w) for k in r['cats'] for w in banks[k]]\n fresh=[x for x in pool if x not in r['used']]\n if len(fresh)<n:\n  extra=random.sample([x for x in pool if x in r['used']],n-len(fresh))\n  r['used'].difference_update(pool)\n  r['used'].update(extra)\n  random.shuffle(fresh)\n  return extra+fresh\n deck=random.sample(fresh,n)\n r['used'].update(deck)\n return deck\nrooms={}\nlock=threading.Lock()\ndef require(ok,msg='操作已过期'):\n if not ok: raise ValueError(msg)\ndef next_round(r,t):\n for u in r['players'].values():u['solved']=0\n r.update(total=0,turn=r['turn']+1,phase='play',until=t+60,lines=[],rev=r['rev']+1,chat=[],win='',word='')\n r['category'],r['word']=r['deck'].pop()\ndef api(d):\n t=time.monotonic();a=d['a'];code=d.get('code');key=d.get('key')\n if a=='create':\n  for c in list(rooms):\n   if t-rooms[c]['last']>3600:del rooms[c]\n  require(len(rooms)<64,'房间已满')\n  code=str(100000+secrets.randbelow(900000))\n  while code in rooms:code=str(100000+secrets.randbelow(900000))\n  rooms[code]=dict(cats=list(banks),used=set(),last=t,players={},seq=0,phase='wait',turn=-1,rev=0,lines=[],chat=[],win='',word='',until=0)\n require(code in rooms,'房间不存在或已失效')\n r=rooms[code];p=r['players']\n if r['phase'] in ('wait','done'):\n  for k in list(p):\n   if t-p[k]['seen']>90:del p[k]\n if a in ('create','join'):\n  n=d['name'].strip()[:10];require(n,'先填昵称')\n  require(r['phase'] in ('wait','done'),'游戏进行中')\n  require(len(p)<12,'已经满员')\n  require(all(u['name']!=n for u in p.values()),'昵称已被使用')\n  key=secrets.token_urlsafe(24);r['seq']+=1\n  p[key]=dict(name=n,score=0,seen=t,order=r['seq'],seat=next(i for i in range(12) if all(x['seat']!=i for x in p.values())))\n require(key in p,'座位已失效')\n me=p[key];me['seen']=r['last']=t\n if r['phase']=='play' and (t>=r['until'] or t-list(p.values())[r['turn']]['seen']>18):\n  r.update(phase='show',until=t+5)\n if r['phase']=='show' and t>=r['until']:\n  if r['turn']+1==len(p):r['phase']='done'\n  else:next_round(r,t)\n host=min((k for k in p if t-p[k]['seen']<15),key=lambda k:p[k]['order'])\n for u in p.values():\n  if u.get('swap') and (t>=u['swap'][2] or u['swap'][0] not in p):u.pop('swap')\n if a in ('move','accept','cancel'):\n  require(r['phase'] in ('wait','done'),'开局后不能换座')\n  if a=='move':\n   seat=d['seat'];require(type(seat)==int and 0<=seat<12 and seat!=me['seat'])\n   other=next((k for k in p if p[k]['seat']==seat),None)\n   require(not me.get('swap') and (p[other]['order'] if other else 0)==d['target'],'座位已变化，请重试')\n   if other:\n    u=p[other];require(not u.get('swap') and t-u['seen']<15,'对方忙碌或离线')\n    token=secrets.token_hex(6)\n    me['swap']=(other,False,t+20,token);u['swap']=(key,True,t+20,token)\n   else:me['seat']=seat\n  else:\n   req=me.get('swap');require(req and req[3]==d['token'],'请求已失效')\n   u=p[req[0]]\n   if a=='accept':\n    require(req[1]);me['seat'],u['seat']=u['seat'],me['seat']\n   me.pop('swap');u.pop('swap')\n if r['phase'] in ('wait','done'):\n  p=r['players']=dict(sorted(p.items(),key=lambda x:x[1]['seat']))\n if a=='leave':\n  require(r['phase'] in ('wait','done'));del p[key];return {}\n if a=='category':\n  require(key==host and r['phase'] in ('wait','done'),'仅限房主在开局前选题')\n  k=d['category'];require(k=='all' or k in banks)\n  cats=r['cats']\n  if k=='all':r['cats']=list(banks)\n  elif len(cats)==len(banks):r['cats']=[k]\n  elif k not in cats:cats.append(k)\n  elif len(cats)>1:cats.remove(k)\n  else:r['cats']=list(banks)\n if a=='start':\n  require(not Path('../drain').exists(),'即将升级，请稍后刷新再开局')\n  require(key==host and r['phase'] in ('wait','done'))\n  require(len(p)>=2 and all(t-u['seen']<15 for u in p.values()),'至少两人，且所有座位都在线才能开始')\n  for u in p.values():u['score']=0;u.pop('swap',None)\n  r.update(deck=draw(r,len(p)),turn=-1,total=0);next_round(r,t)\n i=list(p).index(key);artist=i==r['turn']\n if a in ('ink','undo','clear','guess','pass'):\n  require(r['phase']=='play' and d['turn']==r['turn'])\n  if a=='guess':\n   require(not artist and not me['solved'])\n   s=d['text'].strip()[:40];require(s and t-me.get('said',-1)>.45,'请稍后再猜');me['said']=t\n   if ''.join(s.split())==r['word']:\n    list(p.values())[r['turn']]['score']+=1\n    if not r['win']:\n     r['until']=min(r['until'],t+30)\n    me['solved']=len(p)-sum(bool(u['solved']) for u in p.values())\n    me['score']+=me['solved']\n    r['win']+=('、' if r['win'] else '')+me['name']\n    r['chat']=(r['chat']+[[me['name'],'✅ 猜中了！+'+str(me['solved'])]])[-16:]\n    if all(j==r['turn'] or u['solved'] for j,u in enumerate(p.values())):r.update(phase='show',until=t+5)\n   else:r['chat']=(r['chat']+[[me['name'],s]])[-16:]\n  else:\n   require(artist)\n   if a=='pass':require(not r['win']);r.update(phase='show',until=t+5)\n   elif a=='ink':\n    v=d['v'];require(4<=len(v)<=300 and len(v)%2==0 and all(type(x)==int and 0<=x<=1000 for x in v) and v[0]<7 and v[1] in (4,10,20,40))\n    require(len(r['lines'])<2500)\n    require(r['total']+len(v)<=50000,'本局画笔用量已满')\n    if d.get('new') or not r['lines']:r['lines'].append([])\n    r['lines'][-1].append(v);r['total']+=len(v)\n   else:\n    if a=='clear':r['lines']=[];r['total']=0\n    elif r['lines']:r['total']-=sum(map(len,r['lines'].pop()))\n    r['rev']+=1\n lines=[b for l in r['lines'] for b in l]\n offset=d.get('offset',0) if d.get('rev')==r['rev'] else 0\n req=me.get('swap')\n return dict(swap=[p[req[0]]['name'],req[1],req[3]] if req else None,cats=r['cats'],sizes=sizes if r['phase'] in ('wait','done') else {},category=r.get('category',''),solved=me.get('solved',0),code=code,key=key,me=i,host=key==host,players=[[u['name'],u['score'],t-u['seen']<15,u['seat'],u['order'],u is p[host]] for u in p.values()],phase=r['phase'],turn=r['turn'],left=max(0,int(r['until']-t+.99)),word=r['word'] if artist or r['phase']!='play' else '',length=len(r['word']),win=r['win'],chat=r['chat'],rev=r['rev'],lines=lines[offset:])\nclass Handler(BaseHTTPRequestHandler):\n protocol_version=\"HTTP/1.1\"\n disable_nagle_algorithm=True\n def setup(self):\n  super().setup();self.connection.settimeout(8)\n def log_message(self,*args):pass\n def send(self,b,typ):\n  self.send_response(200);self.send_header('Content-Type',typ+'; charset=utf-8');self.send_header('Cache-Control','no-store');self.send_header('Content-Length',str(len(b)));self.end_headers();self.wfile.write(b)\n def do_GET(self):\n  if self.path=='/health':\n   with lock:\n    busy=any(r['phase'] in ('play','show') and time.monotonic()-r['last']<90 for r in rooms.values())\n   return self.send(b'busy' if busy else b'ready','text/plain')\n  self.send(page,'text/html')\n def do_POST(self):\n  if self.path!='/game' or self.headers.get('Content-Type')!='application/json':return self.send_error(400)\n  try:\n   n=int(self.headers['Content-Length']);require(0<n<=4096)\n   d=json.loads(self.rfile.read(n))\n   with lock:result=api(d)\n  except ValueError as e:result={'error':str(e)[:80]}\n  except Exception:result={'error':'请求无效'}\n  self.send(json.dumps(result).encode(),'application/json')\nfrom socketserver import TCPServer\nclass LocalGame(ThreadingHTTPServer):\n def server_bind(self):\n  TCPServer.server_bind(self)\n  self.server_name,self.server_port=self.server_address\nif __name__=='__main__':\n ThreadingHTTPServer.request_queue_size=64\n LocalGame(('127.0.0.1',int(sys.argv[1])),Handler).serve_forever()\n","html":"<!doctype html><html lang=zh><meta charset=utf-8><meta name=viewport content=\"width=device-width,initial-scale=1\"><title>你画我猜 · 12 人派对</title>\n<style>\n*{box-sizing:border-box}body{margin:0;color:#242333;background-color:#fff9e9;background-image:radial-gradient(#decfb5 1px,transparent 1px);background-size:20px 20px;font:16px system-ui,sans-serif;text-align:center}main{max-width:840px;margin:auto;padding:18px}header,.row{display:flex;align-items:center;justify-content:space-between;gap:8px}button,input,select{font:inherit;font-weight:750;color:inherit;border:2px solid #242333;border-radius:14px;background:white;padding:10px;min-width:0}button{cursor:pointer;box-shadow:2px 3px #242333}button:active{transform:translateY(2px);box-shadow:none}header{font-weight:900}header button{font-size:14px;border-radius:30px}article{background:#fffefa;border:3px solid;border-radius:26px;padding:clamp(14px,3vw,30px);box-shadow:5px 6px #242333;margin:18px 0}.grid{display:grid;grid-template-columns:repeat(4,1fr);gap:12px;margin:18px 0}.person{border:2px solid;border-radius:17px;padding:10px 3px;min-width:0;overflow:hidden;font-weight:bold}.person span{display:block;font-size:40px}.person input{background:transparent;border:none;text-align:center;width:100%;padding:5px 0;border-radius:6px}.person input:focus{background:white}.primary{background:#ffcf36;width:100%;font-size:21px;padding:14px;margin-top:18px}p{color:#645e70;font-size:14px}h2{margin:5px 0}svg{width:100%;max-width:560px;display:block;margin:10px auto -8px}canvas{background:white;width:100%;border-radius:14px;border:2px solid;touch-action:none;margin:12px 0}.tools{display:flex;gap:9px;flex-wrap:wrap;justify-content:center;align-items:center}.tools button{padding:6px;box-shadow:none}.dot{width:29px;height:29px;border-radius:50%}.on{outline:3px solid #8263fc;outline-offset:2px}dialog{max-width:min(420px,90vw);border:3px solid;border-radius:20px;color:inherit;line-height:1.9}dialog::backdrop{background:#24233388}strong{color:#7544cc}#secret{letter-spacing:4px;font-size:34px;padding:25px 0;background:#fff1bd;border-radius:16px;margin:20px 0}b{overflow-wrap:anywhere}@media(max-width:540px){main{padding:12px}.grid{gap:7px}.person span{font-size:31px}.person{font-size:14px}select{padding:7px}article{margin:14px 0}.row{font-size:14px}canvas{aspect-ratio:1/1}}\n</style>\n<style>canvas{aspect-ratio:5/3!important;margin:6px 0}article{margin:10px 0;padding:14px}.person{font-size:14px;overflow-wrap:anywhere}.person span{font-size:28px}#chat{height:88px;overflow:auto;text-align:left;overflow-wrap:anywhere;margin:8px}#msg{color:#bd382c}input{flex:1;width:100%}#roster{font-size:13px;overflow-wrap:anywhere;line-height:2}#board{margin:8px 0}.grid{gap:6px}button{font-size:15px;touch-action:manipulation}button:active{filter:brightness(.85)}input{font-size:16px}</style>\n<style>\n#pad{display:block;border:0;outline:2px solid #242333;-webkit-touch-callout:none;user-select:none}\n@media(max-width:600px) and (orientation:portrait){\nmain:has(.match){padding:5px}.match{padding:6px;box-shadow:none}.sheet{margin:10px 0}\n}\n@media(orientation:landscape) and (max-height:600px),(orientation:landscape) and (pointer:coarse){\nmain:has(.match){max-width:none;padding:0}\nmain:has(.match)>header,main:has(.match)>#msg{display:none}\n.match{display:grid;grid-template-columns:minmax(0,1fr) clamp(175px,25vw,300px);grid-template-rows:1fr;height:100vh;height:100dvh;gap:10px;margin:0;padding:6px;border:0;background:transparent;box-shadow:none}\n.match>.row,.match>aside{grid-column:2;grid-row:1;min-width:0}\n.match>.row{align-self:start;font-size:13px;height:34px;line-height:16px;overflow-wrap:anywhere}\n#time{white-space:nowrap}\n.sheet{grid-column:1;grid-row:1;min-height:0;min-width:0;display:grid;place-items:center;container-type:size}\n#pad{width:min(100%,166.6667cqh);height:auto;margin:0;border-radius:8px}\n.match>aside{margin-top:38px;min-height:0;overflow:auto;overscroll-behavior:contain;background:#fffefa;border-radius:12px;padding:6px}\n#control{position:sticky;top:-6px;background:#fffefa;padding:6px 0;z-index:1}\n.tools{gap:7px}.tools button,.tools select,form button{font-size:13px;padding:6px 5px;min-height:32px}.tools .dot{width:32px}\n#chat{height:auto;max-height:28dvh;margin:5px;font-size:14px}#chat:empty{display:none}\n#roster{font-size:12px;line-height:1.7;border-top:1px dashed #ccc;padding-top:5px}\n#answer{padding:7px 4px}.match h2{font-size:18px}\n}\n</style><style>.bank{background:#f5f1ff;border-radius:16px;padding:12px;margin:12px 0}.chips{display:flex;gap:8px;flex-wrap:wrap;margin-top:10px}.chips button{flex:auto;font-size:14px;padding:7px;box-shadow:1px 2px #242333}.chips [aria-pressed=true]{background:#ffda55}.chips [aria-pressed=true]:after{content:' ✓'}</style><style>.seats button{padding:6px 2px;font-size:13px;box-shadow:1px 2px #242333}.seats button:disabled{opacity:1;color:#242333;cursor:default}.request{margin:10px 0;background:#fff2bc;padding:8px;border-radius:12px}.request button{padding:6px 10px}</style><main><header>🎨 涂鸦派对 <button onclick=\"rules.showModal()\">玩法说明</button></header><div id=msg></div><section id=app></section></main>\n<dialog id=rules>分享房号给朋友，2～12 人轮流作画。每人 60 秒，不能写字或拼音。首位猜中得本局总人数对应的分数，之后每名递减 1 分，每有一人猜中，画手加 1 分。首位猜中后最多再猜 30 秒，全部猜中提前结束。按座号从小到大轮流画，每人画一次，最高分获胜。掉线后可在原标签页刷新重连。<br><button onclick=\"rules.close()\">明白了</button></dialog>\n<script>\nconst $=s=>document.getElementById(s),A=$('app'),esc=s=>String(s).replaceAll('&','&amp;').replaceAll('<','&lt;').replaceAll('>','&gt;'),icons=[...'🐱🐶🐸🐰🐼🐥🐻🐨🦊🐯🐵🐧'],palette=['#242333','#f54848','#ffad12','#23ad74','#3683ef','#9955de','#ffffff']\nlet session=JSON.parse(sessionStorage.party||'null'),state,view='',busy=false,queue=[],rev=-1,offset=0,ctx,ink=0,active=null,points=[],fresh=false\nfunction home(){\nview='';state=null;session=null;sessionStorage.removeItem('party');queue=[];rev=-1;offset=0\nA.innerHTML=`<svg viewBox=\"0 0 550 158\" stroke=\"#242333\" stroke-width=\"4\" stroke-linejoin=\"round\" stroke-linecap=\"round\">\n<path fill=\"#ffcf36\" d=\"M52 29l6 17 17 5-17 6-6 18-6-18-16-6 16-5Z\"/><path stroke=\"#fa7557\" d=\"M100 105q62 30 157 10t176 1\" fill=\"none\" stroke-width=\"9\"/>\n${[...'你画我猜'].map((x,i)=>'<text font-family=\"sans-serif\" font-weight=\"1000\" font-size=\"82\" fill=\"'+['#ffcd37','#ff866b','#8cd9ff','#b99afa'][i]+'\" transform=\"translate('+(100+i*86)+' '+(i%2?99:106)+') rotate('+(i%2?5:-6)+')\">'+x+'</text>').join('')}\n<g transform=\"rotate(32 490 80)\"><rect x=\"472\" y=\"22\" width=\"35\" height=\"90\" rx=\"8\" fill=\"#ffcf36\"/><path fill=\"#ffa1ac\" d=\"M472 45V30q0-8 8-8h19q8 0 8 8v15Z\"/><path fill=\"#ffe2bb\" d=\"M472 111l18 32 17-32Z\"/><path d=\"M485 133h10l-5 10Z\"/><path fill=\"none\" d=\"M482 69v4m15-4v4m-12 9q5 6 10 0\"/></g><path stroke=\"#8263fc\" fill=\"none\" d=\"M25 105q20-25 28 0t28-3\"/></svg>\n<article><h2>12 人联机局</h2><p>12 类 1200 题 · 房主可自由混搭</p><input id=nick maxlength=10 placeholder=\"你的昵称\"><button class=primary onclick=\"send('create',{name:nick.value})\">创建房间</button><p>或者加入好友的房间</p><div class=row><input id=room inputmode=numeric maxlength=6 placeholder=\"六位房号\"><button onclick=\"send('join',{name:nick.value,code:room.value.trim()})\">加入</button></div></article>`\nroom.value=location.hash.slice(1).match(/^\\d{6}$/)?.[0]||''}\nfunction send(a,data={}){queue.push({a,turn:state?.turn,...data});pump()}\nasync function pump(){\n if(busy||(!session&&!queue.length))return\n busy=true;let q=queue.shift()||{a:'poll'},controller=new AbortController(),timeout=setTimeout(()=>controller.abort(),6000)\n try{\n let s=await (await fetch('/game',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({...session,...q,rev,offset}),signal:controller.signal})).json()\n if(s.error){if(s.error.includes('失效'))home();$('msg').textContent=s.error;return}\n if(q.a=='leave'){location.hash='';home();return}\n if(q.a!='poll'||$('msg').textContent.includes('网络'))$('msg').textContent=''\n session={code:s.code,key:s.key};sessionStorage.party=JSON.stringify(session);state=s;render(s)\n }catch(e){$('msg').textContent='网络中断，请检查连接'+(session?'，正在重连…':'');rev=-1}\n finally{clearTimeout(timeout);last=Date.now();busy=false;if(queue.length)pump()}\n}\nif(!session)home();else pump();setInterval(()=>{if(!busy&&session&&Date.now()-last>(state?.phase===\"play\"?160:800))pump()},80);var last=0;\nfunction picker(s){\n const keys=Object.keys(s.sizes),all=keys.length===s.cats.length,total=s.cats.reduce((n,k)=>n+s.sizes[k],0)\n if(!s.host)return '<p>本局题库 · '+(all?'全部混合':s.cats.join('、'))+'（'+total+' 题）</p>'\n const emoji=[...'📜🍜🐼🍓🎒👏🏀🚕🌈🧑💻🎡']\n return '<div class=\"bank\"><div class=\"row\"><b>选择题库 · 可多选</b><strong>'+total+' 题</strong></div><div class=\"chips\">'+['all',...keys].map((k,i)=>`<button data-cat=\"${k}\" aria-pressed=\"${i?!all&&s.cats.includes(k):all}\" onclick=\"send('category',{category:this.dataset.cat})\">${i?emoji[i-1]+' '+k:'🎲 全部混合'}</button>`).join('')+'</div></div>'\n}\nfunction seats(s,done){\n const q=s.swap,mine=s.players[s.me][3]\n const note=q?'<div class=\"request\">'+(q[1]?esc(q[0])+' 想和你换座 <button onclick=\"replySeat(true)\">同意</button>':'已向 '+esc(q[0])+' 发出换座申请')+' <button onclick=\"replySeat(false)\">'+(q[1]?'拒绝':'取消')+'</button><br><small>申请有效期 20 秒</small></div>':'<p>点空位直接换座，点玩家申请互换 · 按座号轮流画</p>'\n return note+'<div class=\"grid seats\">'+icons.map((x,i)=>{\n const u=s.players.find(v=>v[3]===i),own=i===mine\n return `<button class=\"person\" style=\"background:${own?'#ffdf78':u?'#f1ecff':'#fff'}\" ${own||q||u&&!u[2]?'disabled':''} onclick=\"send('move',{seat:${i},target:${u?u[4]:0}})\"><small>${i+1}号${u?.[5]?' · 房主':''}</small><span>${x}</span>${u?esc(u[0])+(own?' (我)':u[2]?'':' · 离线')+(done?'<br>'+u[1]+' 分':''):'空位'}</button>`\n }).join('')+'</div>'\n}\nfunction replySeat(ok){if(state.swap)send(ok?'accept':'cancel',{token:state.swap[2]})}\nfunction render(s){\n let p=s.players,artist=s.turn===s.me,k=s.phase+s.turn,changed=k!==view\n if(changed){view=k;active=null;points=[];rev=-1;offset=0}\n if(['wait','done'].includes(s.phase)){\n let sig=JSON.stringify([p,s.host,s.cats,s.swap,s.me]);if(!changed&&A.dataset.sig===sig)return;A.dataset.sig=sig;let done=s.phase=='done',max=Math.max(...p.map(x=>x[1]))\n A.innerHTML=`<article><h2>房间 ${s.code} · ${p.length}/12</h2><p>${done?'🏆 '+p.filter(x=>x[1]===max).map(x=>esc(x[0])).join('、')+' 获胜':'将下方网址发给好友，输入昵称后加入'}</p><input readonly onclick=\"this.select()\" value=\"${location.origin}${location.pathname}?v=seats5#${s.code}\">${seats(s,done)}${picker(s)}<button onclick=\"send('leave')\">离开房间</button>${s.host?'<button class=primary onclick=\"send(\\'start\\')\">'+(done?'再来一局':'开始游戏')+'</button>':'<p>等待房主开始</p>'}</article>`\n return}\n if(changed){\n A.innerHTML=`<article class=match><div class=row><b id=label></b><strong id=time></strong></div><div class=sheet><canvas width=1000 height=600 id=pad></canvas></div><aside><div id=control></div><div id=chat></div><div id=roster></div></aside></article>`\n ctx=pad.getContext('2d')\n if(s.phase=='show')control.innerHTML='<h2>答案 · '+esc(s.word)+'</h2>'+(s.win?esc(s.win)+' 猜中了！':'本轮无人猜中')\n else if(artist)setupPad()\n else control.innerHTML='<form class=row onsubmit=\"event.preventDefault();if(answer.value.trim())send(\\'guess\\',{text:answer.value});answer.value=\\'\\'\"><input id=answer autocomplete=off maxlength=40 placeholder=\"猜猜画的是什么？\"><button>发送</button></form>'\n }\n if(s.phase==='play'&&artist&&s.win){const skip=document.querySelector('.tools button:last-child');if(skip)skip.hidden=true}\n if(s.phase==='play'&&s.solved&&$('answer'))control.textContent='✅ 你猜对了！+'+s.solved+' 分，等待其他玩家'\n $('time').textContent=s.left+' 秒'\n $('label').textContent=(s.turn+1)+'/'+p.length+' · '+(s.phase=='show'?'本轮结束':artist?'你画｜'+s.word:p[s.turn][0]+' · '+s.category+' · '+s.length+' 个字')\n if(rev!==s.rev){rev=s.rev;offset=0;ctx.clearRect(0,0,1000,600)}\n s.lines.forEach(paint);offset+=s.lines.length\n const list=p.map(([n,v],i)=>icons[p[i][3]]+esc(n)+' '+v+'分').join('　')\n if($('roster').innerHTML!==list)$('roster').innerHTML=list\n let html=s.chat.map(([n,m])=>esc(n)+' · '+esc(m)).join('<br>')\n if(chat.innerHTML!==html){chat.innerHTML=html;chat.scrollTop=chat.scrollHeight}\n}\nfunction paint([c,w,x,y,...v]){ctx.lineWidth=w;ctx.lineJoin=ctx.lineCap='round';ctx.strokeStyle=palette[c];ctx.beginPath();ctx.moveTo(x,y);ctx.lineTo(x+.01,y);for(let i=0;i<v.length;i+=2)ctx.lineTo(v[i],v[i+1]);ctx.stroke()}\nfunction flush(){if(points.length>=4||fresh&&points.length){send('ink',{new:fresh,v:[ink,ink===6?40:+$('widthSel').value,...points]});fresh=false;points=points.slice(-2)}}\nfunction setupPad(){\n ink=0;control.innerHTML=`<div class=tools>${palette.map((c,i)=>`<button class=\"dot ${i?'':'on'}\" style=\"background:${c}\" onclick=\"document.querySelector('.on').classList.remove('on');this.classList.add('on');ink=${i}\">${i===6?'擦':''}</button>`).join('')}<select id=widthSel><option value=4>细</option><option selected value=10>中</option><option value=20>粗</option></select><button onclick=\"send('undo')\">撤销</button><button onclick=\"send('clear')\">清空</button><button onclick=\"send('pass')\">跳过</button></div>`\n let c=$('pad')\n function add(e){let b=c.getBoundingClientRect();points.push(...[1000*(e.clientX-b.left)/b.width,600*(e.clientY-b.top)/b.height].map(x=>Math.max(0,Math.min(1000,Math.round(x)))));paint([ink,ink===6?40:+widthSel.value,...points.slice(-4)]);if(points.length>=250)flush()}\n c.onpointerdown=e=>{if(active!==null)return;active=e.pointerId;c.setPointerCapture(active);points=[];fresh=true;add(e)}\n c.onpointermove=e=>{if(active===e.pointerId)add(e)}\n c.onlostpointercapture=e=>{if(active===e.pointerId){flush();points=[];active=null}}\n}\n\nsetInterval(()=>{if(active!==null)flush()},120);\n</script></html>\n\n"}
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
