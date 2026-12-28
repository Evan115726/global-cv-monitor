"""Offline regressions for multilingual lead selection and private diagnostics."""
from datetime import date, timedelta
from pathlib import Path
import json
import sys
import tempfile
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'pipeline'))
import collect as c
import monitoring
import procurement as p


class DiscoveryTests(unittest.TestCase):
    def setUp(self):
        self.now = date(2026, 12, 28)
        self.src = dict(name='publisher', region='非洲', url='https://example.org/feed/',
                        official=False, lang='en')
        clock = patch.object(c, 'today', return_value=self.now)
        clock.start()
        self.addCleanup(clock.stop)

    def test_language_and_context(self):
        for phrase in ['ciężarówki', 'รถบรรทุก', 'xe buýt', 'kamyon', 'elbuss', '中联重科',
                       'Синотрак', 'Ekoenergetyka', 'DLL leasing', 'MAN', 'BYD', 'eActros',
                       'electric coach', 'تجميع الحافلات', '新能源重卡']:
            self.assertTrue(c.relevant(self.src, 'https://example.org/a', phrase), phrase)
        for phrase in ['Man United', 'UPS earnings', 'Business news', 'football coach']:
            self.assertFalse(c.relevant(self.src, 'https://example.org/a', phrase), phrase)

    def test_false_positives_in_regional_feeds(self):
        for phrase in ['usine algéro-chinoise', 'mashinostroitelnyj zavod', 'man van de week', 'Volvo EX60']:
            self.assertFalse(c.relevant(dict(self.src,lang='nl',requireCV=True), 'https://example.org/a', phrase))
        self.assertTrue(c.relevant(dict(self.src,lang='nl',requireCV=True), 'https://example.org/a',
                                   'Volvo levert elektrische vrachtwagens'))
        self.assertTrue(c.relevant(self.src, 'https://example.org/a', 'Hino dealer'))

    def test_export_filter_uses_untruncated_headline(self):
        src = dict(self.src, name='卡车网', pattern='/news/')
        html = ('<a href="/news/a" title="新款牵引车进入阿尔及利亚">新款牵引车上市…</a>'
                '<a href="/news/b">新能源重卡在上海交付</a>').encode()
        found, total = c.filter_index(src,30,c.index(html,src))
        self.assertEqual((len(found),total),(1,2))
        self.assertIn('阿尔及利亚',found[0][2])

    def test_calendar_hints_cannot_supply_a_publication_date(self):
        src = dict(self.src, url='https://www.lta.gov.sg/', pattern='/newsroom/')
        html = b'<li><a href="/newsroom/2020/1/a">Bus project</a><span class="date">2020-01-08</span></li>'
        self.assertEqual(list(c.index(html, src))[0][2],date(2020,1,8))
        self.assertEqual(c.filter_index(src,30,c.index(html,src))[0],[])
        src.update(url='https://www.daf.com/', pattern='/news/')
        html = b'<a href="/news/a"><span class="card-date">12/1/2026 - Eindhoven</span>Truck</a>'
        self.assertEqual(list(c.index(html,src))[0][2],date(2026,12,1))
        src.update(url='https://www.chinabuses.com/')
        links = [('https://www.chinabuses.com/overseas/'+d+'/x.html', 'bus news', None)
                 for d in ['2023/0330','2026/1226']]
        rows, _ = c.filter_index(src,30,links)
        self.assertEqual(len(rows),1)
        self.assertIsNone(rows[0][3])

    def test_late_finds_and_dedup_before_limit(self):
        entries = [('https://example.org/'+str(i), 'Bus fleet', self.now) for i in range(13)]
        entries.extend([(entries[-1][0]+'?utm_source=x', 'Truck', self.now),
                        ('https://unrelated.org/1','Truck', self.now)])
        rows, total = c.filter_index(self.src, 30, entries)
        self.assertEqual((len(rows), total), (13, 14))
        history = [dict(source=dict(url=r[1]), companies=[], countries=[], region='非洲',
                        published='2026-12-27') for r in rows[:10]]
        history[0]['documents'] = [dict(url=entries[10][0])]
        other = dict(self.src, name='also', official=True)
        def discover(src, days):
            return [(src, *r[1:]) for r in rows], total
        with tempfile.TemporaryDirectory() as d, patch.object(c, 'CACHE', Path(d)/'.cache'), \
                patch.object(c, 'SOURCES', [self.src, other]), patch.object(c, 'discover', discover), \
                patch.object(c, 'read_article', lambda r, days: dict(url=r[1], published=str(r[3]),
                                                                    official=r[0]['official'])):
            items = c.collect(history, limit=2)
            self.assertEqual({i['url'] for i in items}, {r[1] for r in rows[-2:]})
            self.assertTrue(all(i['official'] for i in items))
            stats = json.loads((c.CACHE/'health.json').read_text())
            self.assertEqual(stats['sources']['also']['known'], 11)
            self.assertEqual(stats['sources']['publisher']['duplicate'], 2)

    def test_fairness_and_recent_first(self):
        leads = []
        for n in range(3):
            src = dict(self.src, name=str(n), region=['欧洲','欧洲','南亚'][n])
            leads.extend((src, f'{n}/{i}', 'truck', self.now) for i in range(20))
        leads.insert(0,(dict(self.src, official=True), 'older','truck',self.now-timedelta(days=8)))
        for slot in range(5):
            queue = c.select_queue(leads, 3, slot)
            self.assertEqual({r[0]['region'] for r in queue[:2]}, {'欧洲','南亚'})
            self.assertEqual(len({r[0]['name'] for r in queue}), 3)
            self.assertEqual(len(c.select_queue(leads, 100, slot)), len(leads))
        self.assertNotEqual(c.select_queue(leads,6,0), c.select_queue(leads,6,1))

    def test_backlog_rotates_but_never_displaces_fresh_leads(self):
        def row(n):
            return (self.src, str(n), 'news', self.now-timedelta(days=n))
        leads = [row(0), row(2), row(3)] + [row(4)]*5 + [row(9), row(15), row(25)]
        self.assertEqual({r[1] for r in c.select_queue(leads,3,1)}, {'0','2','3'})
        sample = c.select_queue(leads,8,2)
        self.assertEqual(sum(r[1]=='4' for r in sample), 4)
        self.assertEqual(sample[-1][1], '25')
        self.assertEqual(len(c.select_queue([row(22),row(29)], 20, 1)), 2)
        self.assertEqual(c.select_queue([], 20, 1), [])

    def test_active_search_only_returns_same_host_and_original_dates(self):
        src = dict(self.src, search=['bus','truck'])
        rows = [dict(title={'rendered':'Bus &amp; fleet'}, date='2026-12-27',
                     link='https://example.org/1', modified='2026-12-28')]
        rows.extend([dict(rows[0], link='https://other.org/2'),
                     dict(rows[0], link='https://example.org/3',date='2020-12-27')])
        with patch.object(c,'download',return_value=json.dumps(rows).encode()) as get:
            t, (found, count) = c.search_index(src, 30, 0)
            self.assertEqual((found[0][2], found[0][3]), ('Bus & fleet', date(2026,12,27)))
            self.assertEqual((len(found),count), (1,2))
            self.assertIn('search='+t,get.call_args.args[0])
            self.assertNotEqual(t,c.search_index(src,30,1)[0])

    def test_directory_and_gap_report(self):
        self.assertEqual(set(c.CAT['regions']),set(monitoring.REGIONAL))
        for s in c.SOURCES:
            self.assertIn(s.get('region','跨区域'), [*c.CAT['regions'],'跨区域'])
        with tempfile.TemporaryDirectory() as tmp, patch.dict('os.environ',{'CV_MONITOR_STATE_DIR':''}):
            cache = Path(tmp)/'.cache'
            status = dict(failed={'a':'timeout'}, sources={'a':dict(region='南亚',tried=0,dated=0)},
                          checkedAt='2026-12-28T15:40:00+08:00',searchFailures={},deferred=3)
            history = [dict(published='2026-12-22',region='欧洲',companies=['比亚迪'],countries=['挪威']),
                       dict(published='2026-12-21',region='欧洲',companies=['宇通'],countries=['芬兰'])]
            for slot in (1,2):
                monitoring.report(cache,c.CAT,history,status,slot,c.save)
            metrics = json.loads((cache/'coverage.json').read_text())
            self.assertEqual(metrics['repeatedFailures'],{'a':2})
            self.assertEqual(metrics['bySourceRegion']['南亚']['failed'],1)
            self.assertIn('芬兰',metrics['countriesWithoutPublication7d']['欧洲'])
            self.assertNotIn('挪威',metrics['countriesWithoutPublication7d']['欧洲'])
            self.assertNotIn('宇通',metrics['companiesWithoutPublication30d'])
            self.assertIn('中联重科',metrics['companiesWithoutPublication30d'])
            self.assertTrue((cache/'search-plan.json').exists())
            self.assertEqual(monitoring.rolling_failures(cache,dict(status,failed={}),c.save),{})
            self.assertEqual(monitoring.staged({'items':[]},None)['newByEventRegion'],{})
            self.assertEqual(monitoring.staged({'items':[dict(id='x',region='北美')]},
                              {'items':[dict(id='x',region='北美',a=1),dict(id='z',region='南亚')]}),
                             dict(newByEventRegion={'南亚':1},revisedByEventRegion={'北美':1}))

    def test_procurement_boundaries_and_session_links(self):
        raw = b'<table id="activeTenders"><tr><td><a href="?session=tmp">1. Supply of buses</a></td><td>REF-1</td><td>date1</td><td>date2</td></tr></table>'
        row = {'publication-number':'123-2026','publication-date':'2026-12-26+01:00',
               'classification-cpv':['34121100'],'notice-title':{'eng':'City buses'},
               'buyer-name':{'deu':['A','B']},'form-type':'result','notice-type':'can-standard'}
        def post(url, payload):
            self.assertEqual(url,p.TED)
            self.assertIn('classification-cpv',payload['query'])
            return json.dumps(dict(notices=[row, row, dict(row, **{'classification-cpv':['12300000']})],
                                   totalNoticeCount=3)).encode()
        out = p.scan(self.now, lambda url:raw, post)
        self.assertNotIn('session',json.dumps(out))
        self.assertFalse(out['failed'])
        self.assertEqual(len(out['notices']),2)
        ted, india = out['notices']
        self.assertEqual((ted['published'],ted['buyer'],ted['form']),('2026-12-26','A / B','result'))
        self.assertIsNone(india['published'])
        self.assertEqual(india['closingLocal'],'date1')

    def test_procurement_partial_results_and_outages(self):
        def post(url,payload):
            if payload['page'] == 1:
                return json.dumps(dict(notices=[],totalNoticeCount=5))
            self.fail('empty page must stop pagination')
        result = p.scan(self.now,lambda url:b'captcha',post)
        self.assertIn('CPPP',result['failed'])
        self.assertTrue(all(r['partial'] for r in result['indexes'].values()))
        def unavailable(*args):
            raise TimeoutError('request failed')
        result = p.scan(self.now, unavailable, unavailable)
        self.assertEqual(len(result['failed']),3)
        self.assertEqual(result['notices'],[])
