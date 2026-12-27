"""Compile a staged word bank. No server access or automatic deployment."""
import argparse, csv, hashlib, json, subprocess, unicodedata
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
BASE = 'fe52e3b3e423f188510ec56e440774d22617c6f77212c781301ff2c19cf64d4f'
FIELDS = ['题目','大类','子类','难度']
LEVELS = ['简单','普通','困难']
CHECKS = ['分类','难度','词形','近义重复','可绘画性','提示泄题']
PENDING = set(FIELDS + ['来源','状态'])
REVIEWED = PENDING | {'审核人','审核说明','检查'}
QUEUE = 'assets/word-bank/queue.json'

def require(ok, msg):
    if not ok:
        raise ValueError(msg)

def key(s):
    return ''.join(x for x in unicodedata.normalize('NFKC',s).casefold()
                   if not x.isspace() and not unicodedata.category(x).startswith('P'))

def git(ref,path):
    return subprocess.check_output(['git','show',ref+':'+path],cwd=ROOT).decode()

def valid(row):
    w,c,h,t = row
    require(all(isinstance(x,str) and x and x.split()==[x] and ',' not in x for x in row),str(row))
    require(t in LEVELS and key(w) and key(w) not in key(c) and key(w) not in key(h),w)

def baseline():
    f = HERE/'baseline.csv'
    require(hashlib.sha256(f.read_bytes().replace(b'\r\n',b'\n')).hexdigest()==BASE,'禁止直接扩写基线')
    with f.open(encoding='utf8',newline='') as src:
        reader = csv.reader(src)
        require(next(reader)==FIELDS,'表头错误')
        rows = list(reader)
    with (HERE/'audit_records.csv').open(encoding='utf8',newline='') as src:
        audit = {r['题目']:r for r in csv.DictReader(src)}
    seen = set()
    for row in rows:
        valid(row)
        w = row[0]
        require(w in audit and audit[w]['标签'] in ('合理','异常') and key(w) not in seen,w)
        seen.add(key(w))
    return rows

def queue(items,rows,previous):
    seen = {key(x[0]) for x in rows}
    with (HERE/'changes.csv').open(encoding='utf8',newline='') as src:
        seen.update(key(r['原题']) for r in csv.DictReader(src) if r['处理']=='别名建议')
    categories = {x[1] for x in rows}
    require(type(items)==list and len(items)>=len(previous),'禁止删除队列记录')
    for i,item in enumerate(items):
        row = [item[x] for x in FIELDS]
        valid(row)
        w,c,h,t = row
        status = item['状态']
        require(key(w) not in seen and c in categories,'重复、别名或未知大类 '+w)
        seen.add(key(w))
        require(isinstance(item['来源'],str) and item['来源'].strip(),w+' 缺少来源')
        require(status in ('待审','通过','驳回','存疑'),w+' 未知状态')
        old = previous[i] if i<len(previous) else None
        if old is None:
            require(status=='待审',w+' 新词必须先提交待审')
        elif old!=item:
            require(old['状态'] in ('待审','存疑') and status!='待审',w+' 不允许改写已结案记录')
            require(all(old[x]==item[x] for x in PENDING-{'状态'}),w+' 审核时不能换词或换分类')
        if status=='待审':
            require(set(item)==PENDING,w+' 待审字段异常')
            continue
        require(set(item)==REVIEWED and all(isinstance(item[x],str) and item[x].strip()
                for x in ['审核人','审核说明']),w+' 缺少审核人或结论')
        checks = item['检查']
        require(isinstance(checks,dict) and set(checks)==set(CHECKS) and
                all(v in ('通过','不通过','存疑') for v in checks.values()),w+' 缺少检查项')
        if status=='通过':
            require(all(v=='通过' for v in checks.values()),w+' 检查未全部通过')
            # A decision in the current diff must be committed before inclusion.
            if old==item:
                rows.append(row)
    return rows

def packs(rows):
    out = {}
    for w,c,h,t in rows:
        out.setdefault(c,{}).setdefault(h,[[],[],[]])[LEVELS.index(t)].append(w)
    for c,groups in out.items():
        require(all(sum(len(g[i]) for g in groups.values())>=12 for i in range(3)),c+' 题数不足')
        for h,g in groups.items():
            groups[h] = [' '.join(words) for words in g]
    return out

def read_bank(release):
    return json.loads(next(l[6:] for l in json.loads(release)['game'].splitlines() if l.startswith('packs=')))

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--base',default='HEAD',help='审核前的 Git 提交')
    ap.add_argument('--out',type=Path,help='写入候选 JSON，不能覆盖发布文件')
    args = ap.parse_args()
    prev = json.loads(git(args.base,QUEUE))
    items = json.loads((ROOT/QUEUE).read_text(encoding='utf8'))
    rows = queue(items,baseline(),prev)
    bank = packs(rows)
    rel = 'deploy/release.json'
    before = read_bank(git(args.base,rel))
    after = read_bank((ROOT/rel).read_text(encoding='utf8'))
    require(after==before or after==bank,'发布题库与已审核版本不一致')
    if args.out:
        require(not args.out.exists(),'输出文件已存在')
        with args.out.open('x',encoding='utf8') as dst:
            json.dump(bank,dst,ensure_ascii=False,indent=2)
    print(len(rows),'题',len(bank),'类，队列',len(items),'条')

if __name__=='__main__':
    main()
