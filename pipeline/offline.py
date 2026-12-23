"""Create a self-contained HTML snapshot for restricted networks."""
import base64
import insights
import industry
import json
import re
import sys
from pathlib import Path
WEB=Path(__file__).resolve().parents[1]/'web'

def datauri(path,mime):
    return 'data:'+mime+';base64,'+base64.b64encode(path.read_bytes()).decode()

def build(output):
    html=(WEB/'index.html').read_text('utf8')
    css=(WEB/'styles.css').read_text('utf8')+'\n'+(WEB/'industry.css').read_text('utf8')
    app=(WEB/'industry.js').read_text('utf8')+'\n'+(WEB/'app.js').read_text('utf8')
    catalog=json.loads((WEB/'data/catalog.json').read_text('utf8'))
    news=json.loads((WEB/'data/news.json').read_text('utf8'))
    reviews=insights.validate(insights.read(),news)
    guides=json.loads((WEB/'data/guides.json').read_text('utf8'))
    dossiers=industry.validate(industry.read(),news,guides)
    available=json.loads((WEB/'photos.json').read_text('utf8'))
    pics={r['id']:available[r['id']] for r in news['items'] if r.get('local') and r['id'] in available}
    def js(value):
        return json.dumps(value,separators=(',',':'),ensure_ascii=False).replace('<',r'\u003c')
    css=css.replace('./atlas.svg',datauri(WEB/'atlas.svg','image/svg+xml'))
    app=app.replace('function photo(r){return r.image?', 'function photo(r){return snapshotImages[r.id]?')
    app=app.replace("r.local?'./thumbs/'+r.id+'.webp':safe(r.image)","snapshotImages[r.id]")
    app=app.replace("r.image?'withphoto'", "snapshotImages[r.id]?'withphoto'")
    start=app.index(' const get=async n=>')
    end=app.index('  catalog=c;',start)
    app=app[:start]+' try{\n  const c='+js(catalog)+',news='+js(news)+',atlas='+js(guides)+',reviews='+js(reviews)+',dossiers='+js(dossiers)+';\n'+app[end:]
    app=app.split('setInterval(()=>')[0]
    app="const snapshotImages="+js(pics)+";\n"+app.replace("'更新于 '","'离线版 · '")
    if 'fetch(' in app or '</script' in app:raise RuntimeError('offline build safety check failed')
    html=html.replace('<script defer src="./industry.js"></script>', '')
    html=html.replace('<link rel="stylesheet" href="./industry.css">', '')
    html=html.replace('./logo.svg',datauri(WEB/'logo.svg','image/svg+xml'))
    html=html.replace('<link rel="stylesheet" href="./styles.css">','<style>'+css+'</style>')
    html=html.replace('<script defer src="./app.js"></script>','')
    html=html.replace('</body>','<script>'+app+'</script></body>')
    output.write_text(html,'utf8')
    print(output.name,len(news['items']),'items',len(pics),'embedded photos')
if __name__=='__main__':
    build(Path(sys.argv[1] if len(sys.argv)>1 else 'offline.html'))

