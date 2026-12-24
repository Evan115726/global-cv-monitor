"""Small rotating samples of dated publisher archives. Never writes to web/."""
import argparse
import concurrent.futures as futures
import datetime as dt
from html import unescape
import json
import re
from urllib.parse import urljoin, urlsplit

from collect import (ARCHIVE_START, AVOID, CACHE, CN, NEWS, RECENT_DAYS, SOURCES,
                     approved, canon, clean, day, download, historical, index,
                     read_article, relevant, save, today, urls)

PRIORITY = re.compile(
    r'\b(?:byd|yutong|foton|sinotruk|faw|dongfeng|shacman|jac|zhongtong|higer|'
    r'maxus|ldv|farizon|sany|xcmg|king long|ckd|skd|assembly|factory|production|'
    r'plant|produção|montagem|planta|assemblaggio|assemblage|homologation)\b', re.I)


def window(start_year, cutoff, slot, offset):
    """Cycle through years first, then months. No state in the repository."""
    years = cutoff.year - start_year + 1
    if years < 1:
        return None
    year = start_year + (slot + offset) % years
    month = 1 + (slot // years + 5 * offset) % (cutoff.month if year == cutoff.year else 12)
    return dt.date(year, month, 1)


def archive_url(src, month, slot):
    pages = src.get('archivePages')
    if pages:
        page = pages['first'] + slot % (1 + pages['last'] - pages['first'])
        url = urljoin(src['url'], pages['pattern'].format(page=page))
    else:
        # WordPress dates here and on the article use local publisher time.
        start = month - dt.timedelta(days=1)
        end = (month + dt.timedelta(days=32)).replace(day=1)
        url = urljoin(src['url'], '/wp-json/wp/v2/posts') + (
            f'?after={start}T23:59:59&before={end}T00:00:00&per_page=100&_fields=link,date,title')
    if not approved(url, src):
        raise ValueError('invalid archive host')
    return url


def discover_archive(src, slot, offset, target=None):
    pages = src.get('archivePages')
    start = src.get('archiveFrom', ARCHIVE_START.year)
    cutoff = today() - dt.timedelta(days=RECENT_DAYS)
    month = target or window(start, cutoff, slot, offset)
    if not month or month.year < start or month > cutoff:
        return [], 'outside collection period'
    url = archive_url(src, month, slot)
    raw = download(url)
    if pages:
        rows = list(index(raw, src))
        if not rows:
            raise ValueError('empty archive index')
    else:
        posts = json.loads(raw)
        if not isinstance(posts, list):
            raise ValueError('invalid archive response')
        rows = [(p['link'], clean(unescape(p['title']['rendered'])), day(p['date'])) for p in posts]
    selected = {}
    for link, title, pub in rows:
        link = canon(link)
        if not historical(pub) or not approved(link, src) or not title or AVOID.search(title):
            continue
        if not pages and pub.replace(day=1) != month:
            continue
        if not pages and not relevant(src, link, title):
            continue
        selected[link] = (src, link, title[:300], pub)
    return list(selected.values()), url


def read_history(row):
    # The date on the full article must agree with the historical index.
    item = read_article(row, None, archive=True)
    if item:
        item['archive'] = True
    return item


def scan(history, slot, target=None, per_source=2):
    known = {link for row in history for link in urls(row)}
    known.update(canon(doc['url']) for row in history for doc in row.get('documents', []))
    sources = [s for s in SOURCES if s.get('archiveFrom') or s.get('archivePages')]
    report = {'checkedAt': dt.datetime.now(CN).isoformat(timespec='seconds'),
              'slot': slot, 'archives': {}, 'failed': {}, 'articleErrors': []}

    def scan_one(pair):
        i, src = pair
        rows, url = discover_archive(src, slot, i, target)
        rows = [r for r in rows if r[1] not in known]
        # Rotate within the month on subsequent visits as well.
        if rows:
            start = (slot // 12) % len(rows)
            rows = rows[start:] + rows[:start]
        rows.sort(key=lambda r: not PRIORITY.search(r[2] + ' ' + urlsplit(r[1]).path.replace('-', ' ')))
        result, errors = [], []
        for row in rows[:per_source]:
            try:
                item = read_history(row)
                if item:
                    result.append(item)
                else:
                    errors.append([row[1], 'no confirmed date/body'])
            except (OSError, ValueError) as exc:
                errors.append([row[1], type(exc).__name__])
        return result, errors, dict(index=url, eligible=len(rows), tried=min(per_source, len(rows)), dated=len(result))

    items = {}
    with futures.ThreadPoolExecutor(5) as pool:
        jobs = {pool.submit(scan_one, pair): pair[1]['name'] for pair in enumerate(sources)}
        for job, name in jobs.items():
            try:
                results, errors, detail = job.result()
                report['archives'][name] = detail
                report['articleErrors'].extend(errors)
                for item in results:
                    items[item['url']] = item
            except (OSError, ValueError, KeyError, TypeError) as exc:
                report['failed'][name] = str(exc)[:140]
    save(CACHE/'archive-health.json', report)
    (CACHE/'archive.json').unlink(missing_ok=True)
    print('Archive indexes:', len(report['archives']), '/', len(sources),
          'dated articles:', len(items), 'failed:', list(report['failed']))
    if not sources or len(report['failed']) * 2 >= len(sources):
        raise RuntimeError('Insufficient archive coverage, leave historical edits out of this run')
    save(CACHE/'archive.json', sorted(items.values(), key=lambda x:(x['published'],x['url'])))


def current_slot():
    now = dt.datetime.now(CN)
    return (now.date()-ARCHIVE_START).days*2 + now.hour//12


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--month', type=lambda m: dt.date.fromisoformat(m+'-01'),
                        help='YYYY-MM for calendar archives. Numbered indexes still rotate.')
    parser.add_argument('--slot', type=int, default=current_slot(),
                        help='reproduce a half-day selection or select a numbered index')
    parser.add_argument('--per-source', type=int, choices=range(1,6), default=2)
    args = parser.parse_args()
    if args.month and not historical(args.month):
        parser.error('month outside archival range')
    scan(json.loads(NEWS.read_text('utf-8'))['items'], args.slot, args.month, args.per_source)
