"""Fetch publisher feeds and verify the original publications. No LLM or keys required."""
import argparse
from html import unescape
from itertools import zip_longest

import procurement
import concurrent.futures as futures
import datetime as dt
import json
import os
from pathlib import Path
import re
import time
import urllib.error
import urllib.parse as U
import urllib.request as HTTP
from email.utils import parsedate_to_datetime
from xml.etree import ElementTree as ET
from bs4 import BeautifulSoup

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / 'web/data'
NEWS = DATA / 'news.json'
CACHE = ROOT / '.cache'
SOURCES = json.loads((ROOT/'pipeline/sources.json').read_text())
CAT = json.loads((DATA/'catalog.json').read_text())
ARCHIVE_START = dt.date(2015, 1, 1)
RECENT_DAYS = 30
ARTICLE_LIMIT = 320
CN = dt.timezone(dt.timedelta(hours=8))
AGENT = 'CV-Monitor/1.0 (+public-news-reader)'
# Keywords identify leads only. Editorial checks determine eligibility.
CORE = re.compile(
    r'connected vehicles?|vehicle connectivity|auto(?:mobile)? (?:ban|imports?|tariffs?)|Chinese (?:vehicles?|cars?|autos?)|'
    r'motor vehicle (?:imports?|manufactur|safety)|H\.?\s*R\.?\s*8730\b|联网汽车|汽车禁令|汽车准入|商用车进口|'
    r'heavy.duty|light.duty|commercial vehicle|truck|tractor.trailer|charging hub|fleet|lorry|(?:motor|electric |intercity |touring |luxury )coach(?:es)?\b|'
    r'\b(bus(es)?|vans?|vans?pace|LCV|HGV|pickup|pick-up|e-?bus|H2haul|IAA|(?-i:MAN)|DAF|JAC|Fuso|Ford Pro)\b|'
    r'industri(al|el) accelerator|road freight|transporter|semitrailer|eSprinter|'
    r'camion|lkw|lastwagen|transporter|nutzfahrzeug|autobus|autocar|utilitaire|poids lourd|'
    r'camión|furg[oó]|autob[uú]s|vehículos industriales|caminh|ônibus|pesados|picape|'
    r'busse|грузов|автобус|пикап|фургон|тягач|автопром|'
    r'autocarri|furgoni|trasporto merci|autotrasport|fermo mezzi|autocarro|pesanti|'
    r'trekker|vrachtwagen|bestelwagen|bedrijfswagen|bussen|truk\b|kendaraan niaga|angkutan barang|'
    r'الشاحنات|شاحنة|شاحنات|الحافلات|حافلة|أتوبيس|المركبات التجارية|'
    r'ciężarów|ciezarow|pojazd.{0,8}użytkow|ciągnik siodłowy|autokar|dostawcz|'
    r'lastbil|ladddepå|ellastbil|elbuss|tunga fordon|lastvogn|lastebil|'
    r'kamyon|otobüs|otobus|çekici|ticari araç|hafif ticari|minibüs|'
    r'รถบรรทุก|รถโดยสาร|รถบัส|รถกระบะ|รถตู้|xe tải|xe buýt|xe khách|xe đầu kéo|xe bán tải|'
    r'tractor unit|prime mover|jeepney|matatu|busway|mobil niaga|'
    r'camiones|caminhões|colectivos|onibus|ônibus|microb[uú]s|tractocami[oó]n|'
    r'Einride|flotas? de carga|flotas? de transporte|transporte de carga|autotransporte|Geotab|'
    r'e-mobility transition|electric mobility policy|commercial e-mobility|'
    r'электробус|грузоперевоз|коммерческ.{1,4} транспорт|газель|фуры|'
    r'重卡|轻卡|中卡|微卡|专用车|公交车|客车|卡车|牵引车|环卫车|商用车|'
    r'fleet emissions|zero.emission heavy|heavy vehicle|vehicle emissions|truck toll|road charging|tachograph|goods vehicle|AFIF|Euro 7|road freight|Foton|BYD|Sinotruk|FAW |Dongfeng|Shacman|Yutong|Zhongtong|King Long|Chery|Delivan|Maxus|'
    r'Farizon|Sany |XCMG|Daimler|Mercedes-Benz|Volvo|Scania|Iveco|Isuzu|\bHino\b|Milence|'
    r'出海|海外|出口|国际市场|在外|印尼|东南亚|南美|非洲|欧洲|中东|巴西|越南|俄罗斯|澳大利亚|泰国|'
    r'马来西亚|新加坡|缅甸|中亚|沙特|埃及|墨西哥|哈萨克|巴基斯坦|印度|英国|法国|西班牙|德国|南非', re.I)
AVOID = re.compile(r'^test$|^jaaroverzicht\b|\b(vagas|empregos|obituary|quiz|podcast|webinar|trainee|sponsored|recrutement)\b|招聘|人才招募', re.I)

def keywords(words):
    # Bound Latin names (e.g. DLL, UPS) without requiring spaces in Chinese.
    terms = [re.escape(w) if re.search('[一-鿿]', w) else r'(?<!\w)' + re.escape(w) + r'(?!\w)'
             for w in words]
    return re.compile('|'.join(terms), re.I)


TOPICS = keywords([word for words in CAT['tracking'].values() for word in words])
PARTNERS = keywords(CAT['trackingContext'])
FIRMS = keywords([*CAT['china'], *(n for n in CAT['foreign'] if n != 'MAN'), 'Zoomlion', 'JMC', 'Golden Dragon',
                  'Ankai', 'SuperPanther', 'DeepWay', 'Higer', 'Tata Motors', 'Ashok Leyland',
                  'Hyundai Truck', 'Freightliner', 'Peterbilt', 'Kenworth', 'LDV Maxus',
                  'Синотрак', 'Шакман', 'Ютонг', 'Донгфенг', 'XCIENT', 'Aumark', 'Auman'])
CONTEXT = re.compile(r'\b(?:commercial|depot|leasing|freight|logistics|haulage|delivery vehicles?|'
                     r'powertrain|fuel cells?|axles?|refuse|traction batteries|telematics)\b|'
                     r'物流车|公交|动力电池|车队|重载|城配|车桥|氢能', re.I)


OVERSEAS = keywords([
    *'海外 出海 境外 出口 国际市场 全球化 全球布局 外贸 海外版 亚太 东盟 欧盟 南美 北欧 北非 美洲 一带一路 印尼 沙特 越南 俄语区 海湾 中东欧'.split(),
    *CAT['regions'], *(c for countries in CAT['regions'].values() for c in countries.split())
])


def today():
    return dt.datetime.now(CN).date()

def save(file, data):
    file.parent.mkdir(exist_ok=True,parents=True)
    tmp=file.with_suffix(file.suffix+'.tmp')
    tmp.write_text(json.dumps(data,ensure_ascii=False,indent=2)+'\n','utf-8')
    os.replace(tmp,file)

def canon(url):
    try:
        u=U.urlsplit(url.strip())
        if u.scheme!='https' or not u.hostname or u.username or u.password or u.port not in (443,None):
            return ''
        params=sorted((k,v) for k,v in U.parse_qsl(u.query) if not k.lower().startswith(('utm_', 'fbclid', 'gclid', 'mc_')))
        return U.urlunsplit(('https',u.hostname.lower(),u.path or '/',U.urlencode(params),''))
    except (ValueError,AttributeError):
        return ''

def host(url):
    return U.urlsplit(url).hostname.removeprefix('www.')

def approved(url,source):
    return bool(canon(url)) and host(url)==host(source['url'])

class SafeRedirect(HTTP.HTTPRedirectHandler):
    def redirect_request(self,req,fp,code,msg,headers,newurl):
        if not canon(newurl) or host(newurl)!=host(req.full_url):
            raise ValueError('redirect left publisher domain')
        return super().redirect_request(req,fp,code,msg,headers,newurl)

def download(url, *, payload=None):
    for retry in range(2):
        try:
            headers={'User-Agent':AGENT,'Accept':'text/html,application/rss+xml,application/xml,*/*;q=0.5'}
            data=None
            if payload is not None:
                headers.update({'Content-Type':'application/json','Accept':'application/json'})
                data=json.dumps(payload).encode('utf-8')
            req=HTTP.Request(url,data=data,headers=headers)
            with HTTP.build_opener(SafeRedirect).open(req,timeout=14) as resp:
                body=resp.read(3500001)
                if len(body)>3500000: raise ValueError('size limit')
                return body
        except urllib.error.HTTPError as e:
            if e.code not in [500,502,503,504] or retry: raise
        except (TimeoutError,urllib.error.URLError):
            if retry: raise
        time.sleep(1.5)

def clean(s):
    return ' '.join(str(s or '').split())

def day(raw):
    raw=clean(raw)
    if not raw:return None
    try:return dt.date.fromisoformat(raw[:10])
    except ValueError:pass
    m=re.search(r'(20\d\d)[年/-](\d\d?)[月/-](\d\d?)',raw)
    if m:
        try:return dt.date(*map(int,m.groups()))
        except ValueError:return None
    m=re.search(r'(\d{1,2}) de ([a-z]+) de (20\d\d)',raw.lower())
    if m:
        months='enero febrero marzo abril mayo junio julio agosto septiembre octubre noviembre diciembre'.split()
        try:return dt.date(int(m[3]),months.index(m[2])+1,int(m[1]))
        except ValueError:return None
    try:return parsedate_to_datetime(raw).date()
    except (TypeError,ValueError,OverflowError):pass
    for fmt in ('%B %d, %Y','%B %d,%Y','%d %B %Y','%d.%m.%Y','%d/%m/%Y'):
        try:return dt.datetime.strptime(raw,fmt).date()
        except ValueError:pass

def fresh(d,days):
    return d is not None and 0 <= (today()-d).days < days

def historical(d):
    return d is not None and ARCHIVE_START <= d <= today()-dt.timedelta(days=RECENT_DAYS)

def rss(raw,scan_content=False):
    if b'<!ENTITY' in raw.upper():raise ValueError('XML entities rejected')
    root=ET.fromstring(raw.lstrip())
    for n in root.iter():
        n.tag=n.tag.split('}')[-1]
    for tag in ('item','entry'):
        for entry in root.iter(tag):
            link=entry.find('link')
            if link is None:continue
            url=link.get('href') or link.text
            title=clean(entry.findtext('title'))
            # Daily legislative digests use dates as titles. Check the text of the debates.
            if scan_content:
                body=entry.findtext('encoded') or entry.findtext('description') or entry.findtext('summary') or ''
                # The same day's digest can be amended after the RSS body was cached.
                if not fresh(day(entry.findtext('pubDate')),3) and not CORE.search(BeautifulSoup(body,'html.parser').get_text(' ',strip=True)):continue
            # 'updated' and 'lastBuildDate' are never publication dates.
            date=entry.findtext('pubDate') or entry.findtext('published') or entry.findtext('date')
            yield url,title,day(date)

def index(raw,src):
    doc=BeautifulSoup(raw.decode('utf-8','replace'),'html.parser')
    for a in doc.select('a[href]'):
        u=U.urljoin(src['url'],a['href'])
        if not re.search(src['pattern'],u):continue
        title=clean(a.get_text(' ',strip=True) or a.get('title') or '')
        if src['name']=='卡车网' and len(clean(a.get('title'))) > len(title.replace('【新闻】','')):
            title=clean(a['title'])
        if len(title)<6:continue
        parent=a.find_parent(['li','article']) or a
        node=parent.select_one('time,.card-subtitle__date,.articlelist__headerTimeDate,.cmp-list__item-date,.atr-column span')
        pub=day(node.get('datetime') or node.text) if node else None
        if host(src['url']) == 'lta.gov.sg':
            date_label = parent.select_one('span.date')
            if date_label:
                pub = day(date_label.get_text(strip=True)) or pub
        elif host(src['url']) == 'daf.com':
            # DAF's English listing prints month/day, not day/month.
            label = a.select_one('.card-date')
            if label:
                try:
                    pub = dt.datetime.strptime(clean(label.text).split()[0], '%m/%d/%Y').date()
                except (ValueError, IndexError):
                    pass
        if not pub:
            m=re.match(r'[a-zA-Z]+ \d{1,2},\s*20\d\d',title)
            if m:pub=day(m.group())
        yield u,title,pub

def relevant(src,url,title):
    # Exclude domain names like "truck..." from keyword matching.
    path=U.unquote(U.urlsplit(url).path).replace('-',' ')
    text = title + ' ' + path
    if src.get('lang') == 'nl':
        # Dutch 'van' is usually a preposition, not a light commercial vehicle.
        text = re.sub(r'\bvan\b', '', text, flags=re.I)
    if src.get('requireCV'):
        # Passenger-car news often has just a shared group name. Require
        # a vehicle, trade measure or industry topic on general auto indexes.
        text = re.sub(r'\b(?:BYD|Chery|Volvo|Mercedes-Benz|Geely|Isuzu)\b', '', text, flags=re.I)
    return bool(src.get('specialist') or src.get('scanContent') or CORE.search(text)
                or TOPICS.search(text) or FIRMS.search(text)
                or (PARTNERS.search(text) and CONTEXT.search(text)))


def wp_rows(raw):
    posts = json.loads(raw)
    if not isinstance(posts, list):
        raise ValueError('invalid publisher response')
    return [(p['link'], clean(unescape(p['title']['rendered'])), day(p['date'])) for p in posts]


def search_index(src, days, slot):
    # Query the publisher directly. Only the title, link and original date
    # are used for discovery. The article must pass the usual checks.
    terms = src['search']
    term = terms[(slot + sum(map(ord, src['name']))) % len(terms)]
    start = today() - dt.timedelta(days=days)
    url = U.urljoin(src['url'], '/wp-json/wp/v2/posts') + '?' + U.urlencode({
        'search':term, 'after':str(start)+'T00:00:00', 'per_page':12, '_fields':'link,date,title'})
    if not approved(url, src):
        raise ValueError('unexpected search host')
    return term, filter_index(src, days, wp_rows(download(url)))


def discover(src,days):
    content=download(src['url'])
    if src.get('format') == 'wp':
        entries = wp_rows(content)
    elif 'pattern' in src:
        entries = index(content,src)
    else:
        entries = rss(content,src.get('scanContent',False))
    rows, total = filter_index(src, days, entries)
    if not total:raise ValueError('no parseable publisher entries')
    return rows, total


def filter_index(src, days, entries):
    found={}
    total=0
    for url,title,pub in entries:
        url=canon(url)
        if not approved(url,src) or not title:continue
        total+=1
        if pub and not fresh(pub,days+1):continue
        # Pinned links can be several years old. Use the directory only
        # to skip stale listings, never as evidence of a publication date.
        if not pub and host(url) == 'chinabuses.com':
            folder = re.search(r'/overseas/(20\d\d)/(\d\d)(\d\d)/', url)
            if folder:
                hint = day('-'.join(folder.groups()))
                if hint and (today()-hint).days > days:
                    continue
        if AVOID.search(title):continue
        if src['name']=='卡车网' and not OVERSEAS.search(title):continue
        special=src['name'] in {'福田汽车','宇通客车','沃尔沃卡车','斯堪尼亚','MAN','客车网','Sustainable Bus','Sustainable Truck & Van','Van Fleet World','TRM24','戴姆勒卡车','France Routes'}
        if not special and src['name']!='卡车网' and not relevant(src,url,title):continue
        if url not in found:found[url]=(src,url,title[:300],pub)
    return list(found.values()),total

def article_date(doc, publisher=''):
    # Local date labels take precedence over timestamps stored in UTC.
    selectors={'daf.com':'li.list-inline-item','fmcsa.dot.gov':'div.mb-4',
               'solarisbus.com':'time.b-box--hero-article__date',
               'en.yutong.com':'.detail-box .tit-box p',
               'global.toyota':'p.date','tatamotors.com':'.title-summary span.smallTitle',
               'jameelmotors.com':'.main-title-wrapper .location-date-clock-wrapper .location-label',
               '2015-2019.kormany.hu':'.article-head h4'}
    for n in doc.select(selectors[publisher]) if publisher in selectors else ():
        text=clean(n.get_text())
        if publisher=='tatamotors.com':
            text=text.removeprefix('Press release - ')
        if publisher=='jameelmotors.com':
            text=text.replace(' ,',',')
        if publisher=='2015-2019.kormany.hu':
            text=re.sub(r' \d+:\d+ [AP]M$','',text)
        if re.fullmatch(r'20\d{2}\.\d{2}\.\d{2}',text):
            return day(text.replace('.','-'))
        text=re.sub(r'^\w+[,] ', '', text).replace('. ', ' ')
        date=day(text)
        if date:return date
        try:return dt.datetime.strptime(text,'%b %d, %Y').date()
        except ValueError:pass
    # Publisher-specific visible labels before structured metadata.
    for n in doc.select('.card-subtitle__date,.article-info .time,.art_mes,.newdet_tp_le_date,.main section.part .date,.text-bold .cmp-text p'):
        date=day(n.get_text(' ',strip=True))
        if date:return date
    for n in doc.select('meta[property="article:published_time"],meta[name="datePublished"],meta[itemprop="datePublished"],meta[name="article:published_time"]'):
        date=day(n.get('content'))
        if date:return date
    for n in doc.select('script[type="application/ld+json"]'):
        match=re.search(r'"datePublished"\s*:\s*"([^"]+)"',n.get_text())
        if match and day(match[1]):return day(match[1])
    for n in doc.select('time[itemprop="datePublished"],time.published,.gem-c-metadata__list dd time,.ecl-description-list__definition time,.article__date'):
        date=day(n.get('datetime') or n.get_text(strip=True))
        if date:return date

def read_article(row,days,*,archive=False):
    src,url,headline,feed_date=row
    if not approved(url,src):raise ValueError('unexpected article origin')
    doc=BeautifulSoup(download(url).decode('utf-8','replace'),'html.parser')
    pub=article_date(doc,host(url))
    if archive and (not pub or (feed_date and pub!=feed_date) or not historical(pub)):
        return None
    if pub and feed_date and abs((pub-feed_date).days)>1:return None
    pub=pub or feed_date
    if not archive and not fresh(pub,days):return None
    title=doc.select_one('meta[property="og:title"]')
    title=clean(title.get('content') if title else (doc.title.get_text() if doc.title else headline))
    if host(url)=='solarisbus.com' and doc.select_one('h1'):
        title=clean(doc.select_one('h1').get_text(' ',strip=True))
    image=doc.select_one('meta[property="og:image"]')
    image=canon(U.urljoin(url,image.get('content',''))) if image else ''
    if not approved(image,src) or not re.search(r'\.(?:webp|jpe?g|png)(?:\?|$)',image,re.I):image=''
    for n in doc.select('script,style,nav,footer,aside,form,noscript,.related-posts,.sidebar,.comments-area,.newsletter'):
        n.decompose()
    body=doc.select_one('.entry-content,.article-delcont .details,.pages_art,.article-content,.news-detail,.newdet_con,.td-post-content,.main section.part,.article__body,.article-body,.wp-block-post-content,article,main,.main-grid') or doc
    if host(url)=='volvotrucks.com':
        body=doc.select_one('.main-grid') or body
    text=clean(body.get_text(' ',strip=True))
    if src.get('scanContent'):
        hits=list(CORE.finditer(text))
        if not hits:return None
        # Keep surrounding sentences even when an action is near the end of a long session.
        spans=[]
        for hit in hits:
            start,end=max(0,hit.start()-370),hit.end()+410
            if spans and start<=spans[-1][1]:spans[-1][1]=end
            else:spans.append([start,end])
        text=' … '.join(text[start:end] for start,end in spans)
    text=text[:7200]
    if len(text)<180 or not title or re.search('captcha|access denied|just a moment|one moment, please|404 not found|attention required',title,re.I):return None
    if src['name']=='卡车网' and not OVERSEAS.search(headline+' '+title+' '+text):return None
    return dict(url=url,name=src['name'],official=src['official'],lang=src['lang'],published=str(pub),headline=title[:250],body=text,image=image)

def urls(row):
    return {canon(x['url']) for x in [row['source'],*row.get('related',[])]}

def interleave(groups):
    return [r for layer in zip_longest(*groups) for r in layer if r is not None]


def rotate(rows, slot):
    if not rows:
        return rows
    n = slot % len(rows)
    return rows[n:] + rows[:n]


def select_queue(leads, limit, slot):
    """Cover fresh feeds first, rotate the backlog within each region and publisher."""
    buckets = {}
    for row in leads:
        src, _, _, pub = row
        # The index often has only a date. Include the boundary day and
        # leave exact 72-hour validation to the editor with the original.
        tier = 0 if fresh(pub, 4) else 1 if not pub or fresh(pub, 7) else 2
        buckets.setdefault(tier, {}).setdefault(src.get('region', '跨区域'), {}).setdefault(
            src['name'], []).append(row)
    queues = [[], [], []]
    for tier, regions in sorted(buckets.items()):
        groups = []
        for region in rotate(sorted(regions), slot):
            sources = []
            for name, rows in sorted(regions[region].items()):
                rows.sort(key=lambda r: r[3] or dt.date.min, reverse=True)
                # Keep the first lead in the current week. Rotate the rest
                # between daily runs so the same headlines cannot monopolize it.
                if tier == 2:
                    rows = rotate(rows, slot)
                elif rows:
                    rows = rows[:1] + rotate(rows[1:], slot)
                sources.append(rows)
            sources = rotate(sources, slot)
            sources.sort(key=lambda rows: not rows[0][0]['official'])
            groups.append(sources)
        # One turn per region, one article per publisher before a second.
        queues[tier] = interleave(interleave(groups))
    # Fill remaining capacity from this week and undated sources, leaving
    # one place in five for older leads while both queues still have entries.
    fresh_rows, week, backlog = queues
    result = fresh_rows[:limit]
    left = limit - len(result)
    older = min(len(backlog), max(left // 5, left - len(week)))
    return result + week[:left - older] + backlog[:older]


def collect(history, days=RECENT_DAYS, limit=ARTICLE_LIMIT):
    from monitoring import report
    known = {link for i in history for link in urls(i)}
    known.update(canon(doc['url']) for row in history for doc in row.get('documents', []))
    now = dt.datetime.now(CN)
    slot = now.date().toordinal()*2 + now.hour//12
    counts, failed, leads, errors = {}, {}, {}, []
    queries, search_errors, discovered = {}, {}, {}
    stats = {s['name']:dict(region=s.get('region','跨区域'), eligible=0, known=0,
                            duplicate=0, discovered=0, tried=0, dated=0, errors=0)
             for s in SOURCES}

    def parallel(fn, items, workers):
        with futures.ThreadPoolExecutor(workers) as pool:
            tasks = {pool.submit(fn, t, days):t for t in items}
            for f in futures.as_completed(tasks):
                yield tasks[f], f

    print(f'Scanning {len(SOURCES)} publisher indexes', flush=True)
    for source, f in parallel(discover, SOURCES, 7):
        name = source['name']
        try:
            discovered[name], counts[name] = f.result()
        except Exception as exc:
            failed[name] = str(exc)[:140]

    extra = [s for s in SOURCES if s.get('search')]
    for source, f in parallel(lambda s, d: search_index(s, d, slot), extra, 5):
        name = source['name']
        try:
            term, (rows, total) = f.result()
            queries[name] = dict(term=term, index=total, eligible=len(rows))
            discovered.setdefault(name, []).extend(rows)
        except Exception as exc:
            search_errors[name] = str(exc)[:140]

    # Resolve duplicate URLs independently of network completion order.
    for source in sorted(SOURCES, key=lambda s: not s['official']):
        name = source['name']
        stat = stats[name]
        for row in discovered.get(name, []):
            stat['eligible'] += 1
            url = row[1]
            if url in known:
                stat['known'] += 1
            elif url in leads:
                stat['duplicate'] += 1
            else:
                stat['discovered'] += 1
                leads[url] = row
    queue = select_queue(leads.values(), limit, slot)
    print(f'Reading {len(queue)} of {len(leads)} distinct links', flush=True)
    items = []
    for row, f in parallel(read_article, queue, 6):
        stat = stats[row[0]['name']]
        stat['tried'] += 1
        try:
            item = f.result()
            if item:
                items.append(item)
                stat['dated'] += 1
        except Exception as exc:
            stat['errors'] += 1
            errors.append([row[1], type(exc).__name__])
    items.sort(key=lambda r:(r['published'], r['official'], r['url']), reverse=True)
    status = dict(checkedAt=now.isoformat(timespec='seconds'), feeds=counts, failed=failed,
                  articleErrors=errors, discovered=len(leads), tried=len(queue), verified=len(items),
                  searches=queries, searchFailures=search_errors, sources=stats,
                  deferred=len(leads)-len(queue))
    save(CACHE/'health.json',status)
    save(CACHE/'candidates.json',items)
    report(CACHE, CAT, history, status, slot, save)
    print(f"Parsed {len(counts)}/{len(SOURCES)} sources. {len(queue)} links checked, {len(items)} dated articles. Failed feeds: {list(failed)}",flush=True)
    if len(counts)*3 < len(SOURCES) or (len(queue)>=6 and len(errors)>=len(queue)*.8):
        raise RuntimeError('Insufficient source coverage; archive was not changed')
    return items


if __name__=='__main__':
    p=argparse.ArgumentParser()
    p.add_argument('--days',type=int,default=RECENT_DAYS,choices=range(1,RECENT_DAYS+1))
    p.add_argument('--limit',type=int,default=ARTICLE_LIMIT)
    p.add_argument('--history',type=Path,default=NEWS)
    p.add_argument('--recent-only',action='store_true',help='skip the independent archive scan')
    a=p.parse_args()
    if a.limit < 1:
        p.error('--limit must be positive')
    history=json.loads(a.history.read_text())['items']
    for filename in ('archive.json','archive-health.json','procurement.json','stage-coverage.json',
                     'health.json','candidates.json','coverage.json','search-plan.json'):
        (CACHE/filename).unlink(missing_ok=True)
    collect(history,a.days,a.limit)
    notices = procurement.scan(today(), download, lambda url, data: download(url, payload=data))
    save(CACHE/'procurement.json', notices)
    print('Procurement leads:',len(notices['notices']),'failed indexes:',list(notices['failed']),flush=True)
    if not a.recent_only:
        from archive import scan, current_slot
        scan(history,current_slot())

