"""Prepare only reviewed changes. Never publish candidates or change the checkout."""
import json
from collect import NEWS, CACHE, save
from editor import delta, snapshot
from sync import validate
import insights
from monitoring import staged


def prepare(history, leads, edits, photos):
    change = delta(history, leads, edits)
    if not change['upserts']:
        return None
    for row in change['upserts']:
        if row['id'] in photos:
            row['local'] = True
    result = snapshot(history, change)
    validate(result, history)
    print('Verified changes:', [r['title'] for r in change['upserts']])
    return result


def main():
    def read(path):
        return json.loads(path.read_text('utf-8'))
    output = CACHE / 'news.json'
    review_output = CACHE / 'insights.json'
    metrics = CACHE/'stage-coverage.json'
    for path in (output, review_output, metrics):
        path.unlink(missing_ok=True)
    history = read(NEWS)
    photos = NEWS.parent.parent/'photos.json'
    edits = read(CACHE/'edits.json')
    leads = read(CACHE/'candidates.json')
    if any(edit.get('archive') is True for edit in edits):
        # Do not silently downgrade an archive lead to a current feed item.
        archive = read(CACHE/'archive.json')
        if any(r.get('archive') is not True for r in archive):
            raise ValueError('invalid archive cache')
        leads.extend(archive)
    result = prepare(history, leads, edits,
                     read(photos) if photos.exists() else {})
    if result is None:
        save(metrics, staged(history, result))
        print('No news changes. Keep the existing file and timestamp.')
        return
    previous = insights.read()
    reviewed = insights.stage_reviews(history, result, edits, previous)
    if reviewed != previous:
        save(review_output, reviewed)
        print('Staged', len(reviewed), 'editorial reviews in', review_output)
    save(metrics, staged(history, result))
    save(output, result)
    print('Staged', len(result['items']), 'items in', output)


if __name__ == '__main__':
    main()
