"""补偿条款。业务写入与关联状态变更共享一个事务。"""
import unicodedata
from domain.clauses import ClausesRecord as Model
from runtime.validation import require, shape, check

TABLE = 'clauses'
COMMAND = 'issue'
TITLE = '补偿条款'
INPUTS = {
    'clause': 'str',
    'scope': 'str',
    'after_hours': 'int',
    'until_hours': 'int',
    'tags': 'list',
    'wording': 'str',
    'current': 'bool',
}
OUTPUTS = []


def apply(_u, body):
    shape(body, INPUTS)
    clause = check('clause', body['clause'], str)
    scope = check('scope', body['scope'], str)
    after_hours = check('after_hours', body['after_hours'], int)
    until_hours = check('until_hours', body['until_hours'], int)
    tags = check('tags', body['tags'], list)
    wording = check('wording', body['wording'], str)
    current = check('current', body['current'], bool)

    old = _u.one(TABLE, clause)
    require(scope in ('domestic', 'international', 'all'), 'unknown_scope')
    require(0 <= after_hours < until_hours and tags, 'invalid_clause')
    require(not old or old['scope'] == scope, 'scope_locked')
    tags = sorted({unicodedata.normalize('NFKC', t).casefold().strip() for t in tags if t.strip()})
    require(tags, 'no_topics')
    return _u.save(TABLE, {
        'clause': clause,
        'scope': scope,
        'after_hours': after_hours,
        'until_hours': until_hours,
        'tags': tags,
        'wording': wording,
        'current': current,
    })
