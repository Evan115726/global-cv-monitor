"""Prepare only reviewed changes. Never publish candidates or change the checkout."""
import json
from collect import NEWS, CACHE, save
from editor import delta, snapshot
from sync import validate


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
    output.unlink(missing_ok=True)
    history = read(NEWS)
    photos = NEWS.parent.parent/'photos.json'
    result = prepare(history, read(CACHE/'candidates.json'), read(CACHE/'edits.json'),
                     read(photos) if photos.exists() else {})
    if result is None:
        print('No news changes. Keep the existing file and timestamp.')
        return
    save(output, result)
    print('Staged', len(result['items']), 'items in', output)


if __name__ == '__main__':
    main()
