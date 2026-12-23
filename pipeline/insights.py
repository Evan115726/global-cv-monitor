"""Reviewed editorial layer, indexed by permanent article ID. No network or AI at build time."""
import json
import re
from collections import defaultdict
from pathlib import Path

FILE = Path(__file__).resolve().parents[1] / 'web/data/insights.json'
KINDS = ('市场信号', '竞争信号', '战略启示')
CLOSED = ('已核实', '已终止')
FILLER = re.compile(r'持续关注市场|跟踪后续订单|关注车辆投运情况|值得持续关注|有待进一步观察|'
                    r'具有重要战略意义|深远影响|把握市场机遇|关注后续市场发展|全行业必然|全行业普遍')


def require(ok, message):
    if not ok:
        raise ValueError('insights: ' + message)


def read():
    return json.loads(FILE.read_text(encoding='utf-8'))


def numbers(s):
    return set(re.findall(r'\d+(?:[,.]\d+)*', s))


def check_text(s, low, high, source, field):
    require(isinstance(s, str) and low <= len(s.strip()) <= high and s.strip() == s
            and not re.search(r'[<>\r\n]|https?://', s), field + ' length or markup')
    require(not FILLER.search(s), field + ' generic wording')
    require(numbers(s) <= numbers(source), field + ' unsupported number')


def anchor(item, row):
    basis = item.get('basis')
    require(isinstance(basis, str) and 5 <= len(basis) <= 100 and basis in row['summary'],
            row['id'] + ' missing or outdated summary evidence')
    return basis


def groups(note, key, fields, limit=3):
    values = note.get(key, [])
    require(isinstance(values, list) and len(values) <= limit, key + ' size')
    for item in values:
        require(isinstance(item, dict) and set(item) == set(fields.split()), key + ' fields')
    return values


def validate_note(note, row):
    require(isinstance(note, dict) and set(note) <=
            {'level', 'reason', 'metrics', 'points', 'checks', 'links'}, 'unknown fields')
    level = note.get('level')
    require(level in ('A', 'B', 'C'), 'missing editorial level')
    source = row['title'] + ' ' + row['summary']
    check_text(note.get('reason'), 8, 85, source, 'reason')
    require(note['reason'].strip('。') not in source, 'reason repeats news')
    if level == 'C':
        require(not any(note.get(k) for k in ('points', 'checks', 'metrics')), 'C is summary only')
    labels = set()
    for m in groups(note, 'metrics', 'label value basis'):
        basis = anchor(m, row)
        check_text(m['label'], 2, 18, source, 'label')
        check_text(m['value'], 1, 24, source, 'value')
        require(m['label'] not in labels and m['value'] in basis and re.search(r'\d|[一二三四五六七八九十百千万]', m['value']),
                'duplicate metric or missing source value')
        require(numbers(m['value']) <= numbers(basis), 'partial number')
        labels.add(m['label'])
    kinds, texts = set(), {note['reason']}
    for p in groups(note, 'points', 'kind basis text'):
        anchor(p, row)
        require(p['kind'] in KINDS and p['kind'] not in kinds, 'invalid/duplicate dimension')
        check_text(p['text'], 12, 150, source, 'point')
        require(p['text'] not in texts and p['text'].strip('。') not in source, 'repeated fact or point')
        kinds.add(p['kind'])
        texts.add(p['text'])
    tasks, questions = set(), set()
    for c in groups(note, 'checks', 'id subject question verify basis'):
        anchor(c, row)
        require(isinstance(c['id'], str) and re.fullmatch('[a-z][a-z0-9-]{1,39}', c['id'])
                and c['id'] not in tasks, 'invalid or duplicate check ID')
        check_text(c['subject'], 2, 42, source, 'subject')
        check_text(c['question'], 6, 90, source, 'question')
        check_text(c['verify'], 8, 95, source, 'verification source')
        require(c['question'].endswith('？') and c['question'] not in questions, 'open question required')
        tasks.add(c['id'])
        questions.add(c['question'])


def validate(notes, news):
    """Use only explicit links. Never infer closure from a matching company or a later date."""
    rows = {r['id']: r for r in news['items']}
    require(isinstance(notes, dict) and notes.keys() <= rows.keys(), 'unknown article')
    for key, note in notes.items():
        validate_note(note, rows[key])
    events = defaultdict(list)
    for key, note in notes.items():
        seen = set()
        for link in groups(note, 'links', 'newsId checkId status basis', 12):
            anchor(link, rows[key])
            parent, task, status = link['newsId'], link['checkId'], link['status']
            require(parent in notes and parent != key and rows[parent]['published'] <= rows[key]['published'],
                    'invalid predecessor')
            require(any(c['id'] == task for c in notes[parent].get('checks', [])), 'unknown check')
            require(status in ('进展', *CLOSED) and (parent, task) not in seen, 'invalid resolution')
            seen.add((parent, task))
            events[parent, task].append((rows[key]['published'], status))
    for dates in events.values():
        finished = [date for date, state in dates if state in CLOSED]
        require(not finished or (len(finished) == 1 and finished[0] == max(d for d, _ in dates)),
                'conflicting check resolution')
    return notes


def stage_reviews(old, news, edits, notes):
    """Attach the winning source after deduplication. Never re-key earlier checks."""
    original = {r['id']: r for r in old['items']}
    revised = dict(notes)
    from collect import canon
    by_url = {canon(e['url']): e for e in edits}
    for row in news['items']:
        key = row['id']
        before = original.get(key)
        if before and before['source']['url'] == row['source']['url']:
            continue
        edit = by_url.get(row['source']['url'])
        require(edit and 'insight' in edit, 'review required for ' + key)
        candidate = edit['insight']
        if key in notes:
            previous = notes[key]
            require({c['id'] for c in previous.get('checks', [])} <=
                    {c['id'] for c in candidate.get('checks', [])}, 'lost check history')
            require(all(l in candidate.get('links', []) for l in previous.get('links', [])), 'lost links')
        revised[key] = candidate
    return validate(revised, news)


if __name__ == '__main__':
    feed = json.loads(FILE.with_name('news.json').read_text(encoding='utf-8'))
    notes = validate(read(), feed)
    done = {(l['newsId'], l['checkId']) for n in notes.values()
            for l in n.get('links', []) if l['status'] in CLOSED}
    for row in feed['items']:
        key = row['id']
        for c in notes.get(key, {}).get('checks', []):
            if (key, c['id']) not in done:
                print(key, c['id'], c['subject'], c['question'], c['verify'])


def preserve(notes, prior):
    """Stop a release from losing reviewed news, questions or their resolutions."""
    require(prior.keys() <= notes.keys(), 'lost reviewed article')
    for key, old in prior.items():
        new = notes[key]
        require({c['id'] for c in old.get('checks', [])} <=
                {c['id'] for c in new.get('checks', [])}, 'lost check history')
        require(all(link in new.get('links', []) for link in old.get('links', [])), 'lost links')
