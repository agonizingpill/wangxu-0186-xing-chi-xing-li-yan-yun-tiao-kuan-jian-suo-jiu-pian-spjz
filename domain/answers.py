"""同问法条款重排的记录、数据约束与检索。"""
from dataclasses import dataclass, asdict, fields
from runtime.validation import check, require
from runtime.codec import decode, encode


@dataclass(slots=True)
class AnswersRecord:
    answer: str
    question: str
    ranked: list
    overlap: dict
    versions: dict
    applied: list
    rev: int

    identity = 'answer'
    schema = """
CREATE TABLE IF NOT EXISTS "answers" (
    "answer" TEXT NOT NULL PRIMARY KEY CHECK(length(trim("answer")) > 0),
    "question" TEXT NOT NULL CHECK(length(trim("question")) > 0),
    "ranked" TEXT NOT NULL CHECK(json_valid("ranked") AND json_type("ranked") = 'array'),
    "overlap" TEXT NOT NULL CHECK(json_valid("overlap") AND json_type("overlap") = 'object'),
    "versions" TEXT NOT NULL CHECK(json_valid("versions") AND json_type("versions") = 'object'),
    "applied" TEXT NOT NULL CHECK(json_valid("applied") AND json_type("applied") = 'array'),
    "rev" INTEGER NOT NULL CHECK(rev > 0)
);
CREATE INDEX IF NOT EXISTS "answers_question" ON "answers"("question", "answer");
"""

    def __post_init__(self):
        self.answer = check('answer', self.answer, str)
        self.question = check('question', self.question, str)
        self.ranked = check('ranked', self.ranked, list)
        self.overlap = check('overlap', self.overlap, dict)
        self.versions = check('versions', self.versions, dict)
        self.applied = check('applied', self.applied, list)
        self.rev = check('rev', self.rev, int)
        require(self.rev > 0, 'invalid_revision')

    def as_record(self):
        return asdict(self)

    def difference(self, previous):
        if previous is not None:
            require(previous[self.identity] == self.answer, 'different_record')
            require(previous['rev'] + 1 == self.rev, 'revision_gap')
        else:
            require(self.rev == 1, 'no_predecessor')
        before = previous or {}
        changes = {}
        for field, value in self.as_record().items():
            if field in ('rev', self.identity):
                continue
            if field not in before or before[field] != value:
                changes[field] = {'from': before.get(field), 'to': value}
        return changes

    def write(self, db):
        parameters = (
            self.answer,
            self.question,
            encode(self.ranked),
            encode(self.overlap),
            encode(self.versions),
            encode(self.applied),
            self.rev,
        )
        db.execute('''
            INSERT INTO "answers" ("answer", "question", "ranked", "overlap", "versions", "applied", "rev")
            VALUES (?, ?, ?, ?, ?, ?, ?)
            ON CONFLICT("answer") DO UPDATE SET
                "question" = excluded."question",
                "ranked" = excluded."ranked",
                "overlap" = excluded."overlap",
                "versions" = excluded."versions",
                "applied" = excluded."applied",
                "rev" = excluded."rev"
        ''', parameters)

    @classmethod
    def unpack(cls, row):
        return cls(
            answer=row['answer'],
            question=row['question'],
            ranked=decode(row['ranked']),
            overlap=decode(row['overlap']),
            versions=decode(row['versions']),
            applied=decode(row['applied']),
            rev=row['rev'],
        ).as_record()

    @classmethod
    def find(cls, db, ref):
        row = db.execute(
            'SELECT * FROM "answers" WHERE "answer" = ?', (ref,)
        ).fetchone()
        if row is None:
            return None
        return cls.unpack(row)

    @classmethod
    def scan(cls, db):
        cursor = db.execute('SELECT * FROM "answers" ORDER BY "answer"')
        return [cls.unpack(item) for item in cursor]

    @classmethod
    def select(cls, db, criteria, limit, offset):
        kinds = {column.name: column.type for column in fields(cls)}
        clauses = []
        parameters = []
        require(type(criteria) is dict, 'invalid_filter')
        for name, raw in criteria.items():
            require(name in kinds, 'unknown_filter', name)
            kind = kinds[name]
            value = check(name, raw, kind)
            if kind in (dict, list):
                value = encode(value)
            clauses.append(f'"{name}" = ?')
            parameters.append(value)
        condition = ' AND '.join(clauses) or '1'
        source = ' FROM "answers" WHERE ' + condition
        count = db.execute('SELECT COUNT(*)' + source, parameters).fetchone()[0]
        cursor = db.execute(
            'SELECT *' + source + ' ORDER BY "answer" LIMIT ? OFFSET ?',
            parameters + [limit, offset],
        )
        items = [cls.unpack(row) for row in cursor]
        end = offset + len(items)
        return {'total': count, 'items': items, 'next': end if end < count else None}
