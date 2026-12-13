from tests import StoreCase
from runtime.commands import run, query


class BusinessCases(StoreCase):
    def test_lookup_outcome(self):
        self.before(3)
        result = run(self.path, 'lookup', {'answer': 'a', 'question': 'q'})
        for column, expected in {'ranked': ['A', 'B']}.items():
            self.assertEqual(expected, result[column])
        self.assertEqual(result, query(self.path, 'answers', 'a'))

    def test_answers_filter(self):
        self.before(4)
        items = query(self.path, 'answers', criteria={'answer': 'a'})
        self.assertEqual(1, items['total'])
        self.assertEqual('a', items['items'][0]['answer'])

    def test_lookup_idempotent_retry(self):
        self.before(3)
        body = {'answer': 'a', 'question': 'q'}
        result = run(self.path, 'lookup', body, token='retry')
        snapshot = self.state()
        self.assertEqual(result, run(self.path, 'lookup', body, token='retry'))
        self.assertEqual(snapshot, self.state())

    def test_lookup_stale_write(self):
        self.before(4)
        self.denied('lookup', {'answer': 'a', 'question': 'q'}, 'outdated', expected=0)

    def test_answers_history(self):
        self.before(len(self.flow))
        latest = query(self.path, 'answers', 'a')
        versions = query(self.path, 'answers', 'a', history=True)
        self.assertEqual(latest, versions[-1]['snapshot'])
        self.assertEqual(list(range(1, latest['rev']+1)), [v['rev'] for v in versions])

    def test_missing_answer(self):
        self.before(3)
        body = {'answer': 'a', 'question': 'q'}
        del body['answer']
        self.denied('lookup', body, 'missing')

    def test_unknown_or_used_after_4(self):
        self.before(4)
        self.denied('lookup', {'answer': 'a', 'question': 'q'}, 'unknown_or_used')
