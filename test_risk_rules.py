"""Exhaustive checks against the 7-question specification, not model accuracy."""
import unittest
import json
from pathlib import Path
from collections import Counter
from itertools import product
import risk_rules as rules


class TestContextRules(unittest.TestCase):
    def test_shared_sample_cases(self):
        data=json.loads((Path(__file__).parent/'samples/canh_bao_hoan_canh.json').read_text(encoding='utf-8'))
        for case in data['cases']:
            with self.subTest(case=case['id']):
                result=rules.evaluate(case['answers'],case['essays'],data['rules_version'])
                for key in ('score','level','active_essays'):
                    self.assertEqual(result[key],case[key])

    def test_all_128_combinations_and_breakdown(self):
        counts = Counter()
        direct = accumulated = 0
        for values in product(('Không', 'Có'), repeat=7):
            answers = list(values)
            result = rules.evaluate(answers)
            expected = sum(w for w, a in zip((2, 2, 2, 3, 3, 3, 2), answers) if a == 'Có')
            self.assertEqual(result['score'], expected)
            self.assertEqual(sum(d['points'] for d in result['details']), expected)
            has_direct = any(answers[i] == 'Có' for i in (3, 4, 5))
            self.assertEqual(result['level'], 'Cao' if has_direct or expected >= 4 else 'Trung bình' if expected else 'Thấp')
            counts[result['level']] += 1
            direct += has_direct
            accumulated += result['level'] == 'Cao' and not has_direct
        self.assertEqual(counts, {'Thấp': 1, 'Trung bình': 4, 'Cao': 123})
        self.assertEqual((direct, accumulated), (112, 11))
        self.assertEqual(rules.evaluate(['Có'] * 7)['score'], 17)

    def test_conditional_essays_and_no_scoring_of_free_text(self):
        low = ['Không'] * 7
        self.assertEqual(rules.evaluate(low)['active_essays'], ['T1'])
        selected = ['Có', 'Không', 'Có', 'Không', 'Không', 'Không', 'Có']
        result, assessment = rules.assessment(selected, {'T2': ' tìm việc ', 'T3': 'a' * 500})
        self.assertEqual(result['active_essays'], ['T2', 'T3', 'T4'])
        self.assertEqual(assessment['essays']['T2'], 'tìm việc')
        self.assertEqual(result, rules.evaluate(selected))
        for essays in ({'T1': 'wrong context'}, {'T2': 'a'*501}, {'unknown': ''}, {'T2': 4}):
            with self.assertRaises(ValueError):
                rules.evaluate(selected, essays)

    def test_reject_missing_unknown_answers_and_old_version(self):
        for answers in ([], ['Không']*5, ['Không']*8, ['Không']*6+[''], ['Không']*6+[True]):
            with self.assertRaises(ValueError):
                rules.evaluate(answers)
        with self.assertRaises(ValueError):
            rules.evaluate(['Không']*7, version='ChuVi-rules-2.0')

    def test_catalog_mutations_do_not_change_rules(self):
        c = rules.catalog()
        c['questions'][0]['weight'] = 99
        self.assertEqual(rules.evaluate(['Có']+['Không']*6)['score'], 2)
