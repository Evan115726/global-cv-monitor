"""Validate the editorial links shared by the company, project and channel views."""
import json
import re
from datetime import date, datetime, timedelta, timezone
from pathlib import Path
from urllib.parse import urlsplit

FILE = Path(__file__).resolve().parents[1] / 'web/data/industry.json'


def read():
    return json.loads(FILE.read_text(encoding='utf-8'))


def need(condition, message):
    if not condition:
        raise ValueError('industry: ' + message)


def index(rows):
    by_id = {}
    for row in rows:
        key = row['id']
        need(re.fullmatch('[a-z0-9-]+', key) and key not in by_id, f'invalid or duplicate ID {key}')
        by_id[key] = row
    return by_id


def validate(db, feed, guides):
    now = datetime.now(timezone(timedelta(hours=8))).date()
    news = index(feed['items'])
    sites = index(guides['plants'])
    sources = index(db['sources'])
    need(not sources.keys() & news.keys(), 'source collides with article')
    studies = index(db['studies'])
    companies = index(db['companies'])
    names = {c['name'] for c in companies.values()}
    need(len(names) == len(companies), 'ambiguous company name')
    for s in sources.values():
        u = urlsplit(s['url'])
        need(u.scheme == 'https' and u.hostname and not u.username and not u.password, s['id'])
        need(s['name'] and date.fromisoformat(s['verifiedAt']) <= now, s['id'])
        if s['published']:
            need(s['published'] <= s['verifiedAt'] and date.fromisoformat(s['published']) <= now, s['id'])

    def evidence(key, parent):
        entry = news.get(key) or sources.get(key)
        need(entry is not None, f'missing evidence {key}')
        if entry.get('published'):
            need(entry['published'] <= parent['verifiedAt'], 'source not yet published')
        if key in news:
            need(parent['company'] in entry['companies'] and
                 set(entry['countries']).intersection(parent['countries']), 'wrong article context')
        return entry

    def common(row):
        need(row['countries'] and all(row['countries']) and row['company'], 'empty market')
        need(date.fromisoformat(row['verifiedAt']) <= now, 'future review')

    linked = [s['projectId'] for s in studies.values() if s['projectId']]
    need(len(linked) == len(set(linked)), 'duplicate project timeline')
    for s in studies.values():
        common(s)
        need(s['company'] in names and s['facts'] and s['events'], 'incomplete study')
        project = s['projectId']
        if project:
            p = sites.get(project)
            need(p and p['brand'] == s['company'] and p['country'] in s['countries'], 'wrong project')
        for f in s['facts']:
            need(f['label'] and f['text'], 'missing fact')
            evidence(f['source'], s)
        for e in index(s['events']).values():
            doc = evidence(e['source'], s)
            event = e['eventDate']
            if event:
                day = event + '-01' if len(event) == 7 else event
                need(date.fromisoformat(day) <= now and day <= (doc.get('published') or s['verifiedAt']),
                     'event after publication')
                if e['source'] in news:
                    need((doc.get('eventDate') or '').startswith(event), 'unconfirmed article event date')
    for c in index(db['channels']).values():
        common(c)
        need(c['roles'] and c['brand'] and c['operator'] and c['status'] and c['text'], 'missing channel field')
        need(c['scope'] in {'网络汇总','区域授权','渠道合作','筹备线索','实体网点'}, 'unknown scope')
        if c['scope'] == '实体网点':
            need(len(c['countries']) == 1 and c['status'] in {'已投运','已启用','已授权','已接手'}, 'unconfirmed outlet')
        evidence(c['source'], c)
        if c.get('extra'):
            evidence(c['extra'], c)
        if c.get('studyId'):
            s = studies.get(c['studyId'])
            need(s and s['company'] == c['company'] and set(s['countries']).intersection(c['countries']),
                 'wrong channel relationship')
    return db


def preserve(db, old):
    for group in ('companies','studies','channels','sources'):
        current = index(db[group])
        for key, row in index(old[group]).items():
            need(key in current, 'missing ' + key)
            new = current[key]
            need(new.get('verifiedAt','') >= row.get('verifiedAt',''), 'review date rollback')
            identity = ('name',) if group == 'companies' else ('company', 'projectId', 'brand')
            for field in identity:
                need(row.get(field) == new.get(field), 'changed record identity')
            if group == 'studies':
                need(index(row['events']).keys() <= index(new['events']).keys(), 'lost event')
