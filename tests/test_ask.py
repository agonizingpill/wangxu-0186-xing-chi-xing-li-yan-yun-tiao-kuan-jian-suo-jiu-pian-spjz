from tests import StoreCase
from runtime.commands import run, query


class BusinessCases(StoreCase):
    def test_ask_outcome(self):
        self.before(2)
        result = run(self.path, 'ask', {'question': 'q', 'route': 'domestic', 'hours': 8, 'terms': ['衣物', '延误']})
        for column, expected in {'hours': 8}.items():
            self.assertEqual(expected, result[column])
        self.assertEqual(result, query(self.path, 'questions', 'q'))

    def test_questions_filter(self):
        self.before(3)
        items = query(self.path, 'questions', criteria={'question': 'q'})
        self.assertEqual(1, items['total'])
        self.assertEqual('q', items['items'][0]['question'])

    def test_ask_idempotent_retry(self):
        self.before(2)
        body = {'question': 'q', 'route': 'domestic', 'hours': 8, 'terms': ['衣物', '延误']}
        result = run(self.path, 'ask', body, token='retry')
        snapshot = self.state()
        self.assertEqual(result, run(self.path, 'ask', body, token='retry'))
        self.assertEqual(snapshot, self.state())

    def test_ask_stale_write(self):
        self.before(3)
        self.denied('ask', {'question': 'q', 'route': 'domestic', 'hours': 8, 'terms': ['衣物', '延误']}, 'outdated', expected=0)

    def test_questions_history(self):
        self.before(len(self.flow))
        latest = query(self.path, 'questions', 'q')
        versions = query(self.path, 'questions', 'q', history=True)
        self.assertEqual(latest, versions[-1]['snapshot'])
        self.assertEqual(list(range(1, latest['rev']+1)), [v['rev'] for v in versions])

    def test_missing_question(self):
        self.before(2)
        body = {'question': 'q', 'route': 'domestic', 'hours': 8, 'terms': ['衣物', '延误']}
        del body['question']
        self.denied('ask', body, 'missing')

    def test_case_frozen_after_3(self):
        self.before(3)
        self.denied('ask', {'question': 'q', 'route': 'international', 'hours': 10, 'terms': ['衣物']}, 'case_frozen')
