from tests import StoreCase
from runtime.commands import run, query


class BusinessCases(StoreCase):
    def test_adjudicate_outcome(self):
        self.before(5)
        result = run(self.path, 'adjudicate', {'verdict': 'v', 'answer': 'a', 'correct': 'B', 'excluded': ['A'], 'reason': '已核验垫付发票'})
        for column, expected in {'correct': 'B'}.items():
            self.assertEqual(expected, result[column])
        self.assertEqual(result, query(self.path, 'verdicts', 'v'))

    def test_verdicts_filter(self):
        self.before(6)
        items = query(self.path, 'verdicts', criteria={'verdict': 'v'})
        self.assertEqual(1, items['total'])
        self.assertEqual('v', items['items'][0]['verdict'])

    def test_adjudicate_idempotent_retry(self):
        self.before(5)
        body = {'verdict': 'v', 'answer': 'a', 'correct': 'B', 'excluded': ['A'], 'reason': '已核验垫付发票'}
        result = run(self.path, 'adjudicate', body, token='retry')
        snapshot = self.state()
        self.assertEqual(result, run(self.path, 'adjudicate', body, token='retry'))
        self.assertEqual(snapshot, self.state())

    def test_adjudicate_stale_write(self):
        self.before(6)
        self.denied('adjudicate', {'verdict': 'v', 'answer': 'a', 'correct': 'B', 'excluded': ['A'], 'reason': '已核验垫付发票'}, 'outdated', expected=0)

    def test_verdicts_history(self):
        self.before(len(self.flow))
        latest = query(self.path, 'verdicts', 'v')
        versions = query(self.path, 'verdicts', 'v', history=True)
        self.assertEqual(latest, versions[-1]['snapshot'])
        self.assertEqual(list(range(1, latest['rev']+1)), [v['rev'] for v in versions])

    def test_missing_verdict(self):
        self.before(5)
        body = {'verdict': 'v', 'answer': 'a', 'correct': 'B', 'excluded': ['A'], 'reason': '已核验垫付发票'}
        del body['verdict']
        self.denied('adjudicate', body, 'missing')

    def test_review_exists_after_6(self):
        self.before(6)
        self.denied('adjudicate', {'verdict': 'w', 'answer': 'a', 'correct': 'A', 'excluded': ['B'], 'reason': '复核'}, 'review_exists')

    def test_outdated_clause_after_10(self):
        self.before(10)
        self.denied('adjudicate', {'verdict': 'w', 'answer': 'b', 'correct': 'A', 'excluded': ['B'], 'reason': '复核'}, 'outdated_clause')

    def test_conflicting_feedback_after_4(self):
        self.before(4)
        self.denied('adjudicate', {'verdict': 'v', 'answer': 'a', 'correct': 'B', 'excluded': ['B'], 'reason': '重复'}, 'conflicting_feedback')
