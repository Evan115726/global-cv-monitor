"""Offline publication, source and isolation tests for historical collection."""
from datetime import date, timedelta
from pathlib import Path
import json
import sys
import tempfile
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'pipeline'))
import archive
import collect
from editor import checked, delta, snapshot


class ArchiveTests(unittest.TestCase):
    def setUp(self):
        clock = patch.object(collect, 'today', return_value=date(2026, 12, 24))
        clock.start()
        self.addCleanup(clock.stop)
        self.src = dict(name='Publisher', official=True, lang='en',
                        url='https://example.org/feed/', archiveFrom=2015)
        self.row = (self.src, 'https://example.org/new-buses', 'electric bus', date(2017, 9, 18))
        self.lead = dict(url=self.row[1], name='Publisher', official=True, lang='en',
                         headline='electric bus', body='delivered the electric buses to the local fleet',
                         published='2017-09-18', archive=True)
        self.edit = dict(url=self.row[1], key='test-example-bus-handover', archive=True,
                         published='2017-09-18', evidence=self.lead['body'], status='verified',
                         title='测试车队接收纯电动客车', summary='仅供离线校验的测试文本。'*10,
                         region='欧洲', countries=['英国'], companies=['测试企业'],
                         products=['客车'], tags=['车辆交付'], outbound=False)

    def test_calendar_boundaries(self):
        self.assertFalse(collect.historical(date(2014,12,31)))
        self.assertTrue(collect.historical(date(2015,1,1)))
        for age in (-1, 0, 29, 30, 31, 366):
            pub = collect.today()-timedelta(days=age)
            self.assertEqual(collect.historical(pub), age >= 30)
            self.assertEqual(collect.fresh(pub,30), 0 <= age < 30)
        cutoff = date(2026,11,24)
        periods = {archive.window(2015, cutoff, slot, 7) for slot in range(144)}
        self.assertEqual(len(periods),143)
        self.assertIn(date(2015,1,1),periods)
        self.assertIn(date(2026,11,1),periods)
        self.assertIsNone(archive.window(2027, cutoff, 0, 0))
        url = archive.archive_url(self.src,date(2020,2,1),1)
        self.assertIn('after=2020-01-31T23:59:59',url)
        self.assertIn('before=2020-03-01T00:00:00',url)

    def test_no_modification_date_or_feed_only(self):
        def read(meta):
            body = ('<html><title>Electric bus fleet</title>'+meta+'<article>'+'正文'*130+'</article></html>').encode()
            with patch.object(collect,'download',return_value=body):
                return archive.read_history(self.row)
        self.assertIsNone(read('<meta property="article:modified_time" content="2017-09-18">'))
        self.assertIsNone(read('<meta property="article:published_time" content="2017-09-19">'))
        row=read('<meta property="article:published_time" content="2017-09-18">')
        self.assertTrue(row['archive'])
        self.assertEqual(row['published'],'2017-09-18')

    def test_index_scope(self):
        links=['https://example.org/a','https://external.org/b','https://example.org/a?utm_source=x',
               'https://example.org/older','https://example.org/z']
        posts=[dict(link=link, date='2017-09-18', title=dict(rendered='Electric bus fleet')) for link in links]
        posts[-2]['date']='2016-09-18'
        posts[-1]['title']['rendered']='Sponsored webinar'
        with patch.object(archive,'download',return_value=json.dumps(posts).encode()):
            rows,_ = archive.discover_archive(self.src,1,0,date(2017,9,1))
        self.assertEqual([x[1] for x in rows],['https://example.org/a'])
        bad=dict(self.src,archivePages=dict(pattern='https://external.org/{page}',first=1,last=4))
        with self.assertRaises(ValueError):
            archive.archive_url(bad,date(2020,1,1),1)

    def test_recent_gate_cannot_promote_history(self):
        with self.assertRaises(ValueError):
            checked(dict(self.edit, archive=False), self.lead)
        with self.assertRaises(ValueError):
            checked(self.edit, dict(self.lead, archive=False))
        with self.assertRaises(ValueError):
            checked(dict(self.edit,published='2017-09-19'), self.lead)
        with self.assertRaises(ValueError):
            checked(dict(self.edit, eventDate='2017-10-04',dateEvidence='04'), self.lead)
        self.assertNotIn('archive',checked(self.edit,self.lead))
        recent=dict(self.lead, archive=False,published='2026-12-21')
        self.assertEqual(checked(dict(self.edit,archive=False),recent)['published'],'2026-12-21')
        with self.assertRaises(ValueError):
            checked(dict(self.edit,published='2026-12-21'),dict(recent,archive=True))

    def test_originals_immutable_and_idempotent(self):
        history=dict(updatedAt='2026-12-20T00:00:00Z',items=[])
        change=delta(history,[self.lead],[self.edit])
        staged=snapshot(history,change)
        self.assertEqual(len(staged['items']),1)
        self.assertFalse(delta(staged,[self.lead],[self.edit])['upserts'])
        other=dict(self.lead,url='https://example.org/new',published='2018-08-03')
        edit=dict(self.edit,url=other['url'],published=other['published'])
        self.assertFalse(delta(staged,[other],[edit])['upserts'])
        self.assertEqual(staged['items'][0]['published'],'2017-09-18')

    def test_merge_same_batch_preserves_first_date_and_primary(self):
        earlier=dict(self.lead,url='https://example.org/first',published='2017-09-17',official=False)
        edit=dict(self.edit,url=earlier['url'],published=earlier['published'])
        change=delta(dict(items=[],updatedAt='x'),[earlier,self.lead],[edit,self.edit])
        self.assertEqual(len(change['upserts']),1)
        row=change['upserts'][0]
        self.assertEqual(row['published'],earlier['published'])
        self.assertEqual(row['source']['url'],self.lead['url'])
        self.assertEqual(row['source']['published'],self.lead['published'])
        self.assertEqual(row['related'][0]['url'],earlier['url'])

    def test_no_archive_overwriting_regular_cache(self):
        with tempfile.TemporaryDirectory() as tmp, patch.object(archive,'CACHE',Path(tmp)), \
                patch.object(archive,'SOURCES',[self.src]), patch.object(archive,'download',side_effect=TimeoutError):
            fresh=Path(tmp)/'candidates.json'
            fresh.write_text('[]')
            stale=Path(tmp)/'archive.json'
            stale.write_text('[]')
            with self.assertRaises(RuntimeError):
                archive.scan([],4)
            self.assertFalse(stale.exists())
            self.assertEqual(fresh.read_text(),'[]')
            self.assertIn('Publisher',json.loads((Path(tmp)/'archive-health.json').read_text())['failed'])

    def test_new_feeds(self):
        self.assertEqual(len({s['name'] for s in collect.SOURCES}),len(collect.SOURCES))
        self.assertEqual(len({s['url'] for s in collect.SOURCES}),len(collect.SOURCES))
        for src in collect.SOURCES:
            self.assertTrue(collect.canon(src['url']))
        for title in ('حافلة كهربائية','truk listrik','trasporto merci','eerste vrachtwagen'):
            self.assertTrue(collect.relevant(self.src,self.row[1].replace('new-buses','update'),title))
        self.assertFalse(collect.relevant(self.src,'https://truck.example.org/other','Other topics'))
        info = list(collect.rss(b' <?xml version="1.0"?><rss><item><title>Bus</title><link>https://example.org/</link></item></rss>'))
        self.assertEqual(len(info),1)
        doc=collect.BeautifulSoup('<li class="list-inline-item">Tuesday, December 1, 2026</li>'
            '<script type="application/ld+json">{"datePublished":"20261130T230000Z"}</script>','html.parser')
        self.assertEqual(collect.article_date(doc,'daf.com'),date(2026,12,1))
