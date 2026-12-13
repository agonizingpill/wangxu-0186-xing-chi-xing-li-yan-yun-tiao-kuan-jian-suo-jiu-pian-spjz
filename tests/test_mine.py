from tests import StoreCase
from runtime.commands import run, query


class BusinessCases(StoreCase):
    def test_mine_outcome(self):
        self.before(6)
        result = run(self.path, 'mine', {'verdict': 'v'})
        for column, expected in {'negative': 'A', 'positive': 'B'}.items():
            self.assertEqual(expected, result[column])
        self.assertEqual(result, query(self.path, 'contrasts', 'v'))

    def test_contrasts_filter(self):
        self.before(7)
        items = query(self.path, 'contrasts', criteria={'verdict': 'v'})
        self.assertEqual(1, items['total'])
        self.assertEqual('v', items['items'][0]['verdict'])

    def test_mine_idempotent_retry(self):
        self.before(6)
        body = {'verdict': 'v'}
        result = run(self.path, 'mine', body, token='retry')
        snapshot = self.state()
        self.assertEqual(result, run(self.path, 'mine', body, token='retry'))
        self.assertEqual(snapshot, self.state())

    def test_mine_stale_write(self):
        self.before(7)
        self.denied('mine', {'verdict': 'v'}, 'outdated', expected=0)

    def test_contrasts_history(self):
        self.before(len(self.flow))
        latest = query(self.path, 'contrasts', 'v')
        versions = query(self.path, 'contrasts', 'v', history=True)
        self.assertEqual(latest, versions[-1]['snapshot'])
        self.assertEqual(list(range(1, latest['rev']+1)), [v['rev'] for v in versions])

    def test_missing_verdict(self):
        self.before(6)
        body = {'verdict': 'v'}
        del body['verdict']
        self.denied('mine', body, 'missing')

    def test_unreviewed_or_used_after_6(self):
        self.before(6)
        self.denied('mine', {'verdict': 'unknown'}, 'unreviewed_or_used')

    def test_unreviewed_or_used_after_7(self):
        self.before(7)
        self.denied('mine', {'verdict': 'v'}, 'unreviewed_or_used')
