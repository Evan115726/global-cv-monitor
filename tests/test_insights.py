"""Regression cases from the published archive, including historical follow-ups."""
from copy import deepcopy
import json
from pathlib import Path
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'pipeline'))
import insights
from collect import NEWS

FOTON = 'f39980e0c2b93f9b'
SWU = '1c5fd93b0881222a'
MAN = '5b52cdecc6758aad'
AZ = 'd8380c044f1a1caa'
DELIVERY = '28341e13b325496c'


class ReviewTests(unittest.TestCase):
    def setUp(self):
        self.feed = json.loads(NEWS.read_text('utf-8'))
        self.notes = insights.read()
        self.rows = {r['id']: r for r in self.feed['items']}

    def test_examples(self):
        insights.validate(self.notes, self.feed)
        a, b, c = (self.notes[key] for key in (FOTON, SWU, MAN))
        self.assertEqual([x['level'] for x in (a, b, c)], ['A', 'B', 'C'])
        self.assertEqual({p['kind'] for p in a['points']}, set(insights.KINDS))
        self.assertIn('通用件', b['points'][0]['text'])
        self.assertNotIn('points', c)
        self.assertNotIn('checks', c)
        self.assertNotIn('checks', self.notes['e0faff3c909a49fa'])

    def test_optional_modules_are_independent(self):
        note = self.notes[SWU]
        for field in ('points', 'checks', 'metrics'):
            note.pop(field)
            insights.validate_note(note, self.rows[SWU])

    def test_suppress_unfounded_and_repeated_analysis(self):
        note = self.notes[SWU]
        for patch in [{'text': '此举具有重要战略意义，应持续关注市场发展。'},
                      {'text': '车队采购可能达到4579辆，投资尚未披露。'},
                      {'basis': '无原文支持的采购计划'},
                      {'text': self.rows[SWU]['summary'].split('。')[0]}]:
            with self.subTest(patch=patch), self.assertRaises(ValueError):
                draft = deepcopy(note)
                draft['points'][0].update(patch)
                insights.validate_note(draft, self.rows[SWU])
        with self.assertRaises(ValueError):
            insights.validate_note(dict(note, level='C'), self.rows[SWU])

    def test_bad_metric_or_task(self):
        for field, patch in [('metrics', {'value': '51辆'}), ('checks', {'verify': '看后续'}),
                             ('checks', {'question': '车辆已全部交付。'})]:
            with self.subTest(field=field), self.assertRaises(ValueError):
                draft = deepcopy(self.notes[SWU])
                draft[field][0].update(patch)
                insights.validate_note(draft, self.rows[SWU])

    def test_related_event_must_identify_a_real_prior_check(self):
        link = self.notes[DELIVERY]['links'][0]
        self.assertEqual(link['newsId'], AZ)
        for patch in [{'newsId': DELIVERY}, {'checkId': 'other'}, {'status': '自动完成'},
                      {'basis': '工厂规划年产500辆'}]:
            with self.subTest(patch=patch), self.assertRaises(ValueError):
                draft = deepcopy(self.notes)
                draft[DELIVERY]['links'][0].update(patch)
                insights.validate(draft, self.feed)

    def test_stage_preserves_history_and_needs_new_review(self):
        older = {'items': [row for row in self.feed['items'] if row['id'] != DELIVERY]}
        notes = deepcopy(self.notes)
        later = notes.pop(DELIVERY)
        edit = {'url': self.rows[DELIVERY]['source']['url']}
        with self.assertRaises(ValueError):
            insights.stage_reviews(older, self.feed, [edit], notes)
        edit['insight'] = later
        self.assertEqual(insights.stage_reviews(older, self.feed, [edit], notes), self.notes)
        self.assertNotIn(DELIVERY, notes)
        self.assertEqual(insights.stage_reviews(self.feed, self.feed, [], self.notes), self.notes)
