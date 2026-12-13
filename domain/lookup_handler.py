"""同问法条款重排。业务写入与关联状态变更共享一个事务。"""

from domain.answers import AnswersRecord as Model
from runtime.validation import require, shape, check

TABLE = 'answers'
COMMAND = 'lookup'
TITLE = '同问法条款重排'
INPUTS = {
    'answer': 'str',
    'question': 'str',
}
OUTPUTS = ['ranked', 'overlap', 'versions', 'applied']


def apply(_u, body):
    shape(body, INPUTS)
    answer = check('answer', body['answer'], str)
    question = check('question', body['question'], str)
    one = _u.one
    rows = _u.rows
    old = _u.one(TABLE, answer)
    q = one('questions', question)
    require(q and (not old), 'unknown_or_used')
    overlap, versions, applied = ({}, {}, [])
    for c in rows('clauses'):
        if not c['current'] or c['scope'] not in ('all', q['route']) or (not c['after_hours'] <= q['hours'] < c['until_hours']):
            continue
        hits = set(q['terms']) & set(c['tags'])
        if hits:
            overlap[c['clause']] = len(hits) / len(set(q['terms']) | set(c['tags']))
            versions[c['clause']] = c['rev']
    score = overlap.copy()
    for p in rows('contrasts'):
        pos, neg = (p['positive'], p['negative'])
        if p['fingerprint'] != q['fingerprint'] or versions.get(pos) != p['pos_rev'] or versions.get(neg) != p['neg_rev']:
            continue
        score[pos] += 0.2
        score[neg] -= 0.2
        applied.append(p['verdict'])
    ranked = sorted(score, key=lambda cid: (-score[cid], cid))
    return _u.save(TABLE, {
        'answer': answer,
        'question': question,
        'ranked': ranked,
        'overlap': overlap,
        'versions': versions,
        'applied': applied,
    })
