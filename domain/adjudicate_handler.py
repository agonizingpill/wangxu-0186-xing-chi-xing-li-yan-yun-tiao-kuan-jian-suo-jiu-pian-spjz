"""坐席复核。业务写入与关联状态变更共享一个事务。"""

from domain.verdicts import VerdictsRecord as Model
from runtime.validation import require, shape, check

TABLE = 'verdicts'
COMMAND = 'adjudicate'
TITLE = '坐席复核'
INPUTS = {
    'verdict': 'str',
    'answer': 'str',
    'correct': 'str',
    'excluded': 'list',
    'reason': 'str',
}
OUTPUTS = []


def apply(_u, body):
    shape(body, INPUTS)
    verdict = check('verdict', body['verdict'], str)
    answer = check('answer', body['answer'], str)
    correct = check('correct', body['correct'], str)
    excluded = check('excluded', body['excluded'], list)
    reason = check('reason', body['reason'], str)
    one = _u.one
    rows = _u.rows
    old = _u.one(TABLE, verdict)
    a = one('answers', answer)
    require(a and correct in a['ranked'], 'not_shown')
    require(not old and (not any((v['answer'] == answer for v in rows('verdicts')))), 'review_exists')
    require(excluded and correct not in excluded and set(excluded).issubset(a['ranked']), 'conflicting_feedback')
    for cid in excluded + [correct]:
        require(one('clauses', cid)['rev'] == a['versions'][cid], 'outdated_clause')
    return _u.save(TABLE, {
        'verdict': verdict,
        'answer': answer,
        'correct': correct,
        'excluded': excluded,
        'reason': reason,
    })
