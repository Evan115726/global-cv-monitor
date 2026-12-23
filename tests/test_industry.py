"""Regression checks for the reviewed dossiers and Pages archive guards."""
import json
import os
import sys
import unittest
from copy import deepcopy
from pathlib import Path
from unittest.mock import patch
from urllib.error import HTTPError

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'pipeline'))
import industry
import insights
import sync


class IndustryTest(unittest.TestCase):
    def setUp(self):
        self.db = industry.read()
        self.feed = json.loads(sync.NEWS.read_text('utf-8'))
        self.guides = json.loads(sync.GUIDES.read_text('utf-8'))
        self.notes = insights.read()
        self.studies = industry.index(self.db['studies'])
        self.channels = industry.index(self.db['channels'])

    def check(self):
        industry.validate(self.db, self.feed, self.guides)

    def test_examples(self):
        self.check()
        self.assertNotIn('福田', {c['name'] for c in self.db['companies']})
        self.assertIsNone(self.studies['delivan-eu']['projectId'])
        self.assertEqual(self.studies['sitrak-steyr']['projectId'], 'at-steyr-sinotruk')
        self.assertEqual(len(self.channels['novus-sitrak']['countries']), 4)
        self.assertEqual(self.channels['novus-sitrak']['scope'], '区域授权')
        self.assertEqual(self.channels['delivan-de']['scope'], '筹备线索')

    def test_shared_facility_is_not_the_same_project(self):
        self.studies['sitrak-steyr']['projectId'] = 'at-steyr-superpanther'
        with self.assertRaisesRegex(ValueError, 'wrong project'):
            self.check()

    def test_unconfirmed_facility_is_not_an_outlet(self):
        self.channels['delivan-de']['scope'] = '实体网点'
        with self.assertRaisesRegex(ValueError, 'unconfirmed outlet'):
            self.check()

    def test_article_date_is_not_event_date(self):
        self.studies['byd-sumgayit']['events'][-1]['eventDate'] = '2024-07-02'
        with self.assertRaisesRegex(ValueError, 'unconfirmed article'):
            self.check()

    def test_dangling_and_wrong_market(self):
        self.channels['delivan-de']['source'] = 'missing'
        with self.assertRaisesRegex(ValueError, 'missing evidence'):
            self.check()
        self.channels['delivan-de']['source'] = '8bb4bd4d8424a1fe'
        with self.assertRaisesRegex(ValueError, 'wrong article'):
            self.check()

    def test_cannot_drop_events_or_channels(self):
        old = deepcopy(self.db)
        self.studies['byd-sumgayit']['events'].pop()
        with self.assertRaisesRegex(ValueError, 'lost event'):
            industry.preserve(self.db, old)
        new = deepcopy(old)
        new['channels'].pop()
        with self.assertRaisesRegex(ValueError, 'missing'):
            industry.preserve(new, old)

    def test_cannot_lose_analysis_or_checks(self):
        for key in ('checks', 'links'):
            notes = deepcopy(self.notes)
            next(n[key] for n in notes.values() if n.get(key)).pop()
            with self.assertRaises(ValueError):
                insights.preserve(notes, self.notes)
        with self.assertRaises(ValueError):
            insights.preserve({}, self.notes)

    def scheduled(self, *extra):
        with patch.dict(os.environ, GITHUB_EVENT_NAME='schedule', GITHUB_REF='refs/heads/main'), \
             patch.object(sync, 'published', side_effect=[
                 json.dumps(self.feed), json.dumps(self.guides), sync.IAA.read_text(), *extra
             ]), patch.object(sync, 'run') as build, patch.object(sync, 'copyfile'), \
             patch.object(sync, 'OUT') as out:
            sync.main()
            return build.call_count

    def test_only_dossier_or_review_changes_can_publish(self):
        prior = deepcopy(self.db)
        prior['channels'].pop()
        self.assertEqual(self.scheduled(json.dumps(self.notes), json.dumps(prior)), 2)
        self.assertEqual(self.scheduled('{}', json.dumps(self.db)), 2)

    def test_bootstrap_only_on_known_legacy_site(self):
        miss = HTTPError('https://example.org/', 404, 'missing', {}, None)
        self.assertEqual(self.scheduled('{}', miss, '<section id="geography">'), 2)
        for page in ('', '<section id="geography"><section id="research">'):
            with self.assertRaises(HTTPError):
                self.scheduled('{}', miss, page)

    def test_non_main_release_blocked(self):
        with patch.dict(os.environ, GITHUB_EVENT_NAME='push', GITHUB_REF='refs/heads/dev/pilot'), \
             self.assertRaisesRegex(ValueError, 'main only'):
            sync.main()
