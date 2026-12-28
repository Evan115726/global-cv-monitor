"""Public procurement discovery. Index records never enter the editorial feed."""
import datetime as dt
import json
import re

from bs4 import BeautifulSoup

TED = 'https://api.ted.europa.eu/v3/notices/search'
CPPP = 'https://eprocure.gov.in/epublish/app'
GEM = 'https://bidplus.gem.gov.in/all-bids'
# Buses, goods transport vehicles, heavy vehicles, minibuses, electric buses.
# TED expands CPV hierarchies. Reject unrelated neighbours locally.
CODES = ('34121000', '34130000', '34140000', '34114400', '34144910')
FIELDS = ['publication-number', 'publication-date', 'buyer-name', 'buyer-country',
          'notice-title', 'notice-type', 'form-type', 'classification-cpv']
INDIA_CV = re.compile(r'\b(?:buses|bus|coaches|trucks?|tippers?|vans?|'
                      r'garbage compactors?|commercial vehicles?|lorries|'
                      r'goods carriers?|ambulances?|refuse collection vehicles?)\b', re.I)


def label(field):
    if isinstance(field, dict):
        field = field.get('eng') or next(iter(field.values()), '')
    if isinstance(field, list):
        field = ' / '.join(str(x) for x in field)
    return ' '.join(str(field or '').split())[:500]


def ted_record(row, start, end):
    number = row['publication-number']
    if not re.fullmatch(r'\d{1,8}-\d{4}', number):
        raise ValueError('Unrecognized TED publication number')
    pub = dt.date.fromisoformat(row['publication-date'][:10])
    codes = sorted(set(row.get('classification-cpv') or []))
    if not start <= pub <= end or not any(c.startswith(('34121', '3413', '3414', '341144')) for c in codes):
        return None
    title = label(row.get('notice-title'))
    if not title:
        return None
    return dict(portal='TED', reference=number, published=pub.isoformat(),
                title=title, buyer=label(row.get('buyer-name')) or None,
                buyerCountry=row.get('buyer-country'), cpv=codes,
                form=row.get('form-type'), noticeType=row.get('notice-type'),
                url='https://ted.europa.eu/en/notice/-/detail/' + number)


def cppp_rows(raw):
    # The home page only shows a short selection. Its links contain session
    # tokens. Retain the public index and reference, never the temporary URLs.
    doc = BeautifulSoup(raw, 'html.parser')
    rows = []
    for tr in doc.select('#activeTenders tr'):
        cells = [' '.join(x.stripped_strings) for x in tr.find_all('td', recursive=False)]
        if len(cells) != 4 or not cells[1] or not tr.find('a'):
            continue
        title = re.sub(r'^\d+\.\s*', '', cells[0])
        rows.append(dict(portal='CPPP', title=title[:500], reference=cells[1][:200],
                         published=None, closingLocal=cells[2], bidOpeningLocal=cells[3],
                         form='active-listing', url=CPPP))
    if not rows:
        raise ValueError('CPPP public tender table unavailable')
    return rows


def scan(today, get, post):
    result = dict(notices=[], indexes={}, failed={}, manual=[GEM])
    seen = set()
    # Read the newest window first. An outage in the catch-up window must
    # not wipe notices already found. A capped search is reported as partial.
    for offset, oldest, pages in [(0, 3, 5), (4, 6, 4)]:
        start = today - dt.timedelta(days=oldest)
        end = today - dt.timedelta(days=offset)
        key = 'TED ' + str(start) + '..' + str(end)
        status = result['indexes'][key] = dict(read=0, matched=0, partial=True)
        query = (f'publication-date >= {start:%Y%m%d} AND publication-date <= {end:%Y%m%d}'
                 f' AND classification-cpv IN ({" ".join(CODES)})')
        try:
            for page in range(1, pages + 1):
                payload = dict(query=query, fields=FIELDS, scope='ALL', page=page, limit=100)
                data = json.loads(post(TED, payload))
                rows = data['notices']
                status['total'] = int(data['totalNoticeCount'])
                if data.get('timedOut') or not isinstance(rows, list):
                    raise ValueError('Incomplete TED response')
                for row in rows:
                    item = ted_record(row, start, end)
                    if item and item['reference'] not in seen:
                        result['notices'].append(item)
                        seen.add(item['reference'])
                        status['matched'] += 1
                status['read'] += len(rows)
                if status['read'] >= status['total']:
                    status['partial'] = False
                    break
                if not rows:
                    break
        except (OSError, ValueError, TypeError, KeyError, AttributeError) as exc:
            result['failed'][key] = str(exc)[:140]
    try:
        rows = cppp_rows(get(CPPP))
        leads = [r for r in rows if INDIA_CV.search(r['title'])]
        result['indexes']['CPPP'] = dict(read=len(rows), matched=len(leads), partial=True)
        result['notices'].extend(leads)
    except (OSError, ValueError) as exc:
        result['failed']['CPPP'] = str(exc)[:140]
        result['manual'].append(CPPP)
    return result
