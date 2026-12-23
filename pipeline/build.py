from offline import build,WEB
from pathlib import Path
from shutil import copy2
from subprocess import run
import json
out=WEB.parent/'public'
out.mkdir(exist_ok=True)
file=out/'index.html'
build(file)
(out/'data').mkdir(exist_ok=True)
for name in ('insights.json', 'industry.json'):
    copy2(WEB/'data'/name,out/'data'/name)
copy2(WEB/'iaa.html',out/'iaa.html')
s=file.read_text('utf-8').replace('离线版 · ','更新于 ')
run(['node','--check'],input=s.split('<script>')[-1].split('</script>')[0],text=True,check=True)
file.write_text(s,'utf-8')
# Smaller text-only version for mobile networks
i=s.index('const snapshotImages=')
j=s.index(';\n',i)
s=s[:i]+'const snapshotImages={}'+s[j:]
(out/'lite.html').write_text(s,'utf-8')
print('Published items',len(json.loads((WEB/'data/news.json').read_text())['items']))
