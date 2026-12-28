"""Prevent re-introduction of the legacy production bank."""
from pathlib import Path
import json,re,subprocess
root=Path(__file__).resolve().parents[2]
def check():
 files=subprocess.check_output(['git','ls-files','-z'],cwd=root).decode().split(chr(0))
 for name in files:
  if not name:continue
  if re.search(r'(^assets/word-bank/.*[.](csv|json|txt)$|(^|/)(aliases.json|poetry.txt)$|[.](pem|db|sqlite|key)$)',name):
   raise ValueError('Private data file: '+name)
 for name in ['index.html','deploy/debian.sh','deploy/ubuntu-ecs.sh','deploy/release.json']:
  text=(root/name).read_text(encoding='utf8')
  if re.search(r"""packs\s*=\s*[{]|words\s*=\s*['"].{60}""",text):
   raise ValueError('Embedded word bank: '+name)
 game=json.loads((root/'deploy/release.json').read_text(encoding='utf8'))['game']
 if 'load_bank(d[' not in game:raise ValueError('Missing database bank loader')
if __name__=='__main__':check()
