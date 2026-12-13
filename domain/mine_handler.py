"""难负例采纳。业务写入与关联状态变更共享一个事务。"""

from domain.contrasts import ContrastsRecord as Model
from runtime.validation import require, shape, check

TABLE = 'contrasts'
COMMAND = 'mine'
TITLE = '难负例采纳'
INPUTS = {
    'verdict': 'str',
}
OUTPUTS = ['positive', 'negative', 'pos_rev', 'neg_rev', 'fingerprint']


def apply(_u, body):
    shape(body, INPUTS)
    verdict = check('verdict', body['verdict'], str)
    one = _u.one
    rows = _u.rows
    old = _u.one(TABLE, verdict)
    v = one('verdicts', verdict)
    require(v and (not old), 'unreviewed_or_used')
    a = one('answers', v['answer'])
    fingerprint = one('questions', a['question'])['fingerprint']
    positive = v['correct']
    competitors = [c for c in v['excluded'] if a['overlap'][c] >= a['overlap'][positive] - 0.15]
    require(competitors, 'easy_only')
    negative = min(competitors, key=lambda c: (-a['overlap'][c], c))
    pos_rev, neg_rev = (a['versions'][positive], a['versions'][negative])
    for previous in rows('contrasts'):
        if previous['fingerprint'] == fingerprint and previous['positive'] == positive and (previous['negative'] == negative):
            require(previous['pos_rev'] != pos_rev or previous['neg_rev'] != neg_rev, 'duplicate_pair')
    require(one('clauses', positive)['rev'] == pos_rev and one('clauses', negative)['rev'] == neg_rev, 'stale_pair')
    return _u.save(TABLE, {
        'verdict': verdict,
        'positive': positive,
        'negative': negative,
        'pos_rev': pos_rev,
        'neg_rev': neg_rev,
        'fingerprint': fingerprint,
    })
