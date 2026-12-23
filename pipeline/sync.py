"""Build the main site from the checked-out commit. Pages is only a history guard."""
import json, os, re
import industry, insights
from urllib.error import HTTPError
from collections import Counter
from pathlib import Path
from datetime import datetime, timedelta, timezone, date
from urllib.request import urlopen, Request
from urllib.parse import urlsplit
from subprocess import run
from shutil import copyfile
from sys import executable

ROOT=Path(__file__).resolve().parents[1]
OUT=ROOT/'public'
NEWS=ROOT/'web/data/news.json'
GUIDES=NEWS.with_name('guides.json')
IAA=ROOT/'web/iaa.html'
PUBLIC='https://evan115726.github.io/global-cv-monitor/'


def published(path):
    url=PUBLIC+path
    req=Request(url,headers={'Cache-Control':'no-cache'})
    with urlopen(req,timeout=30) as resp:
        if resp.geturl()!=url:
            raise ValueError('Unexpected redirect from Pages')
        return resp.read().decode('utf-8')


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
    plant_review=date.fromisoformat(book.get('plantsReviewed',book['reviewed']))
    if not date.fromisoformat(previous.get('plantsReviewed',previous['reviewed']))<=plant_review<=datetime.now(timezone(timedelta(hours=8))).date():
        raise ValueError('Invalid plant revision date')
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


def iaa_history(page):
    # The existing timeline contains both object literals and JSON. Never
    # execute scripts supplied by a live page. Count same-day actions too.
    section=page.split('const events=',1)[1].split('];',1)[0]
    keys=Counter(re.findall(
        r'\{\s*"?date"?\s*:\s*"([\d-]+)"\s*,\s*"?published"?\s*:\s*"[\d-]+"'
        r'\s*,\s*"?institution"?\s*:\s*"([^"]+)"\s*,\s*"?phase"?\s*:\s*"([^"]+)"',
        section))
    if not keys or sum(keys.values())!=len(re.findall(r'\{\s*"?date"?\s*:',section)):
        raise ValueError('Unrecognized timeline format')
    return keys


def check_release(feed,book,iaa,online):
    old,previous,prior_iaa=online
    validate(feed,old)
    validate_guides(book,previous)
    if iaa_history(prior_iaa)-iaa_history(iaa):
        raise ValueError('Missing IAA events')
    # A same-day revision (including an IAA-only update) can matter.
    return (feed,book,iaa)!=online


def main():
    feed=json.loads(NEWS.read_text('utf-8'))
    book=json.loads(GUIDES.read_text('utf-8'))
    iaa=IAA.read_text('utf-8')
    trigger=os.getenv('GITHUB_EVENT_NAME')
    if trigger and os.getenv('GITHUB_REF')!='refs/heads/main':
        raise ValueError('Publish from main only')
    online=(feed,book,iaa)
    if trigger:
        online=(json.loads(published('data/news.json')),
                json.loads(published('data/guides.json')),published('iaa.html'))
    changed=check_release(feed,book,iaa,online)
    notes=insights.validate(insights.read(),feed)
    db=industry.validate(industry.read(),feed,book)
    if trigger:
        prior=json.loads(published('data/insights.json'))
        insights.preserve(notes,prior)
        changed |= notes != prior
        try:
            old_db=json.loads(published('data/industry.json'))
        except HTTPError as exc:
            # One-time upgrade from the pre-directory site. Fail closed on outages.
            if exc.code!=404:
                raise
            index=published('index.html')
            if 'id="research"' in index or 'id="geography"' not in index:
                raise
            changed=True
        else:
            industry.preserve(db,old_db)
            changed |= old_db != db
    if trigger=='schedule' and not changed:
        print('Pages matches the checked-in archives and IAA tracker. No deployment.')
        return
    run(['node','--check'],input=iaa.split('<script>')[-1].split('</script>')[0],
        text=True,check=True)
    run([executable,str(ROOT/'pipeline/build.py')],check=True)
    (OUT/'data').mkdir(exist_ok=True,parents=True)
    for path in (NEWS,GUIDES):
        copyfile(path,OUT/'data'/path.name)
    print('Verified',len(feed['items']),'news,',len(book['plants']),'projects,',
          sum(iaa_history(iaa).values()),'IAA events')
    if os.getenv('GITHUB_OUTPUT'):
        with open(os.environ['GITHUB_OUTPUT'],'a') as f:
            print('publish=true',file=f)


if __name__=='__main__':
    main()
