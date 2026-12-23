"""Run with python3 -m unittest discover -s tests."""
from copy import deepcopy
import json
from pathlib import Path
import sys
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'pipeline'))
from stage import prepare
import sync


class PrimaryTest(unittest.TestCase):
    def setUp(self):
        self.online = (json.loads(sync.NEWS.read_text('utf-8')),
                       json.loads(sync.GUIDES.read_text('utf-8')),
                       sync.IAA.read_text('utf-8'))
        self.news, self.guides, self.iaa = deepcopy(self.online)

    def test_idle_scan(self):
        self.assertIsNone(prepare(self.news, [], [], {}))
        self.assertEqual(self.news, self.online[0])

    def test_no_change_schedule(self):
        with patch.dict('os.environ', GITHUB_EVENT_NAME='schedule', GITHUB_REF='refs/heads/main'), \
             patch.object(sync, 'published', side_effect=[
                 json.dumps(self.news), json.dumps(self.guides), self.iaa,
                 sync.insights.FILE.read_text(), sync.industry.FILE.read_text()
             ]) as read, patch.object(sync, 'run') as build:
            sync.main()
            self.assertEqual([x.args[0] for x in read.call_args_list],
                             ['data/news.json', 'data/guides.json', 'iaa.html',
                              'data/insights.json', 'data/industry.json'])
            build.assert_not_called()

    def test_prevent_loss(self):
        for group, key in [(0, 'items'), (1, 'plants'), (1, 'laws')]:
            with self.subTest(section=key):
                changed = deepcopy(self.online)
                changed[group][key].pop()
                with self.assertRaises(ValueError):
                    sync.check_release(*changed, self.online)

    def test_timeline(self):
        missing = self.iaa.replace('const events=[', 'const events=[];const removed=[', 1)
        with self.assertRaises(ValueError):
            sync.check_release(self.news, self.guides, missing, self.online)
        self.assertTrue(sync.check_release(self.news, self.guides, self.iaa+'\n', self.online))

    def test_archive_rollback(self):
        self.news['updatedAt'] = '2000-01-01T00:00:00Z'
        with self.assertRaises(ValueError):
            sync.check_release(self.news, self.guides, self.iaa, self.online)
        self.guides['plantsReviewed'] = '2000-01-01'
        with self.assertRaises(ValueError):
            sync.check_release(self.online[0], self.guides, self.iaa, self.online)
