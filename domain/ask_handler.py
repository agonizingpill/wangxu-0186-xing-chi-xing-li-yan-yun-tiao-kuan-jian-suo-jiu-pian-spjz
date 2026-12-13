"""旅客问法归一。业务写入与关联状态变更共享一个事务。"""
import json
import hashlib
import unicodedata
from domain.questions import QuestionsRecord as Model
from runtime.validation import require, shape, check

TABLE = 'questions'
COMMAND = 'ask'
TITLE = '旅客问法归一'
INPUTS = {
    'question': 'str',
    'route': 'str',
    'hours': 'int',
    'terms': 'list',
}
OUTPUTS = ['fingerprint']


def apply(_u, body):
    shape(body, INPUTS)
    question = check('question', body['question'], str)
    route = check('route', body['route'], str)
    hours = check('hours', body['hours'], int)
    terms = check('terms', body['terms'], list)

    old = _u.one(TABLE, question)
    require(not old, 'case_frozen')
    require(route in ('domestic', 'international') and 0 <= hours <= 8760, 'bad_trip')
    terms = sorted({unicodedata.normalize('NFKC', x).strip().casefold() for x in terms if x.strip()})
    require(terms, 'no_query')
    fingerprint = hashlib.sha256(json.dumps([route, terms]).encode()).hexdigest()
    return _u.save(TABLE, {
        'question': question,
        'route': route,
        'hours': hours,
        'terms': terms,
        'fingerprint': fingerprint,
    })
