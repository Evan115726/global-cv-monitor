"""Publish a verified, self-contained copy of the public vehicle news archive."""
import base64, json, os, re, time
from concurrent.futures import ThreadPoolExecutor
from urllib.error import HTTPError
from pathlib import Path
from datetime import datetime, timedelta, timezone, date
from urllib.request import urlopen, Request
from urllib.parse import urlsplit
from subprocess import run
from sys import executable

ROOT=Path(__file__).resolve().parents[1]
OUT=ROOT/'public'
NEWS=ROOT/'web/data/news.json'
GUIDES=NEWS.with_name('guides.json')
ORIGIN='https://cv-global-radar.vocal-vale-1436.chatgpt.site/data/news.json'
PUBLIC='https://evan115726.github.io/global-cv-monitor/data/news.json'

def fetch(url):
    with urlopen(Request(url,headers={'Accept':'application/json','Cache-Control':'no-cache'}),timeout=30) as resp:
        if resp.geturl()!=url or resp.headers.get_content_type()!='application/json':
            raise ValueError('Unexpected response')
        return json.load(resp)

def validate(feed,old):
    ids=set()
    if datetime.fromisoformat(feed['updatedAt'])<datetime.fromisoformat(old['updatedAt']):
        raise ValueError('Archive cannot roll back')
    today=datetime.now(timezone(timedelta(hours=8))).date()
    for r in feed['items']:
        if not re.fullmatch('[a-z0-9-]{6,64}',r['id']) or r['id'] in ids:
            raise ValueError('Invalid or duplicate ID')
        ids.add(r['id'])
        if not all(isinstance(r[k],str) and r[k] for k in ('title','summary','region')) or not 100<=len(r['summary'])<=200:
            raise ValueError('Bad summary')
        for s in [r['source'],*r.get('related',[]),*r.get('documents',[])]:
            link=urlsplit(s['url'])
            if link.scheme!='https' or not link.hostname or link.username or link.password:
                raise ValueError('Bad source')
            if s.get('published'):date.fromisoformat(s['published'])
        pub=date.fromisoformat(r['published'])
        if pub>today or (r.get('eventDate') and date.fromisoformat(r['eventDate'])>pub):
            raise ValueError('Invalid date')
        for key in ('countries','companies','tags','products'):
            if not isinstance(r[key],list) or not all(isinstance(value,str) for value in r[key]):
                raise ValueError('Invalid metadata')
    if not {r['id'] for r in old['items']}<=ids:raise ValueError('Incomplete history')

def guide_keys(book):
    return {(section, item[key]) for section, key in [('plants','id'),('laws','country')]
            for item in book[section]}

def validate_guides(book, previous):
    review=date.fromisoformat(book['reviewed'])
    if review < date.fromisoformat(previous['reviewed']) or review > datetime.now(timezone(timedelta(hours=8))).date():
        raise ValueError('Invalid guide revision date')
    def fields(obj,*names):
        if not all(isinstance(obj[k],str) and obj[k].strip() for k in names):
            raise ValueError('Missing guide field')
    def refs(items):
        if not isinstance(items,list) or not items:raise ValueError('Missing sources')
        for src in items:
            fields(src,'url','name')
            link=urlsplit(src['url'])
            if link.scheme!='https' or not link.hostname or link.username or link.password:
                raise ValueError('Invalid supporting URL')
    keys=guide_keys(book)
    if (not book['plants'] or not book['laws'] or
            len(keys)!=len(book['plants'])+len(book['laws']) or not guide_keys(previous)<=keys):
        raise ValueError('Missing or duplicate guide entries')
    for p in book['plants']:
        fields(p,'id','brand','site','country','city','partner','models','mode','status','milestone')
        if not re.fullmatch('[a-z0-9-]+',p['id']) or not (-90<=p['lat']<=90 and -180<=p['lon']<=180):
            raise ValueError('Invalid map marker')
        for line in p.get('lines',[p]):
            fields(line,'mode')
            if not isinstance(line['products'],list) or not line['products'] or not all(isinstance(v,str) for v in line['products']):
                raise ValueError('Invalid vehicle list')
        if not isinstance(p['products'],list) or not p['products']:raise ValueError('Empty products')
        refs(p['sources'])
    for market in book['laws']:
        fields(market,'country','focus','action')
        refs(market['topics'])
        for topic in market['topics']:fields(topic,'title','text')

def sync_guides(trigger):
    baseline=json.loads(GUIDES.read_text('utf-8'))
    validate_guides(baseline,baseline)
    prior=None
    if trigger:
        try:
            prior=fetch(PUBLIC.replace('/news.json','/guides.json'))
        except HTTPError as exc:
            if exc.code!=404:raise
        else:
            validate_guides(prior,prior)
            # Multiple releases can share a review day. Only accept a snapshot
            # that preserves every published project and country guide.
            newer=prior['reviewed']>baseline['reviewed']
            same_day=prior['reviewed']==baseline['reviewed']
            if newer or (same_day and guide_keys(baseline)<=guide_keys(prior)):
                validate_guides(prior,baseline)
                baseline=prior
            else:
                validate_guides(baseline,prior)
    try:
        current=fetch(ORIGIN.replace('/news.json','/guides.json'))
        validate_guides(current,baseline)
    except (OSError, ValueError, TypeError, KeyError) as exc:
        print('Retaining verified market guides:',type(exc).__name__)
        current=baseline
    GUIDES.write_text(json.dumps(current,ensure_ascii=False,indent=2)+'\n','utf-8')
    return current!=prior

if __name__=='__main__':
    old=json.loads(NEWS.read_text('utf-8'))
    validate(old,old)
    trigger=os.getenv('GITHUB_EVENT_NAME')
    if trigger:
        try:
            prior=fetch(PUBLIC)
        except HTTPError as exc:
            if exc.code!=404 or trigger!='push': raise
        else:
            # A release may contain a verified archive newer than the running mirror.
            if datetime.fromisoformat(prior['updatedAt']) < datetime.fromisoformat(old['updatedAt']):
                validate(old,prior)
            else:
                validate(prior,old)
                old=prior
    for attempt in range(3):
        try:
            feed=fetch(ORIGIN)
            validate(feed,old)
            break
        except Exception:
            if attempt==2:
                if trigger!='push': raise
                print('Source unreachable. Using verified bundled news.')
                feed=old
                break
            time.sleep(5)
    guides_changed=sync_guides(trigger)
    if trigger=='schedule' and feed['items']==prior['items'] and not guides_changed:
        print('No changes to the news, manufacturing atlas or market guides')
        raise SystemExit(0)
    NEWS.write_text(json.dumps(feed,ensure_ascii=False,indent=2)+'\n','utf-8')
    photos=ROOT/'web/photos.json'
    images=json.loads(photos.read_text('utf-8'))
    def thumbnail(key):
        url=ORIGIN.split('/data/')[0]+'/thumbs/'+key+'.webp'
        try:
            with urlopen(url,timeout=8) as response:
                body=response.read(150001)
                if response.geturl()==url and len(body)<=150000 and body[:4]==b'RIFF' and body[8:12]==b'WEBP':
                    return key,'data:image/webp;base64,'+base64.b64encode(body).decode()
        except OSError:
            pass
        return key,None
    pending=[r['id'] for r in feed['items'] if r.get('local') and r['id'] not in images]
    with ThreadPoolExecutor(4) as pool:
        for key,image in pool.map(thumbnail,pending[:60]):
            if image: images[key]=image
    if pending: photos.write_text(json.dumps(images,separators=(',',':')),'utf-8')
    run([executable,str(ROOT/'pipeline/build.py')],check=True)
    (OUT/'data').mkdir(exist_ok=True)
    (OUT/'data/news.json').write_bytes(NEWS.read_bytes())
    (OUT/'data/guides.json').write_bytes(GUIDES.read_bytes())
    print('Verified',len(feed['items']),feed['updatedAt'])
    if os.getenv('GITHUB_OUTPUT'):
        with open(os.environ['GITHUB_OUTPUT'],'a') as f:print('publish=true',file=f)
