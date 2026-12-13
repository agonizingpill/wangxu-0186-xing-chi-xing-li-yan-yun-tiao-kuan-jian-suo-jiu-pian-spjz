from tests import StoreCase
from runtime.commands import run, query


class BusinessCases(StoreCase):
    def test_issue_outcome(self):
        self.before(0)
        result = run(self.path, 'issue', {'clause': 'A', 'scope': 'all', 'after_hours': 4, 'until_hours': 48, 'tags': ['衣物', '延误'], 'wording': '定额补贴说明', 'current': True})
        for column, expected in {'scope': 'all'}.items():
            self.assertEqual(expected, result[column])
        self.assertEqual(result, query(self.path, 'clauses', 'A'))

    def test_clauses_filter(self):
        self.before(1)
        items = query(self.path, 'clauses', criteria={'clause': 'A'})
        self.assertEqual(1, items['total'])
        self.assertEqual('A', items['items'][0]['clause'])

    def test_issue_idempotent_retry(self):
        self.before(0)
        body = {'clause': 'A', 'scope': 'all', 'after_hours': 4, 'until_hours': 48, 'tags': ['衣物', '延误'], 'wording': '定额补贴说明', 'current': True}
        result = run(self.path, 'issue', body, token='retry')
        snapshot = self.state()
        self.assertEqual(result, run(self.path, 'issue', body, token='retry'))
        self.assertEqual(snapshot, self.state())

    def test_issue_stale_write(self):
        self.before(1)
        self.denied('issue', {'clause': 'A', 'scope': 'all', 'after_hours': 4, 'until_hours': 48, 'tags': ['衣物', '延误'], 'wording': '定额补贴说明', 'current': True}, 'outdated', expected=0)

    def test_clauses_history(self):
        self.before(len(self.flow))
        latest = query(self.path, 'clauses', 'A')
        versions = query(self.path, 'clauses', 'A', history=True)
        self.assertEqual(latest, versions[-1]['snapshot'])
        self.assertEqual(list(range(1, latest['rev']+1)), [v['rev'] for v in versions])

    def test_missing_clause(self):
        self.before(0)
        body = {'clause': 'A', 'scope': 'all', 'after_hours': 4, 'until_hours': 48, 'tags': ['衣物', '延误'], 'wording': '定额补贴说明', 'current': True}
        del body['clause']
        self.denied('issue', body, 'missing')

    def test_scope_locked_after_1(self):
        self.before(1)
        self.denied('issue', {'clause': 'A', 'scope': 'domestic', 'after_hours': 4, 'until_hours': 48, 'tags': ['衣物'], 'wording': '条款', 'current': True}, 'scope_locked')
