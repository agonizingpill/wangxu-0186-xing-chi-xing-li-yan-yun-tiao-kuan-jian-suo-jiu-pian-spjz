"""旅客问法归一的记录、数据约束与检索。"""
from dataclasses import dataclass, asdict, fields
from runtime.validation import check, require
from runtime.codec import decode, encode


@dataclass(slots=True)
class QuestionsRecord:
    question: str
    route: str
    hours: int
    terms: list
    fingerprint: str
    rev: int

    identity = 'question'
    schema = """
CREATE TABLE IF NOT EXISTS "questions" (
    "question" TEXT NOT NULL PRIMARY KEY CHECK(length(trim("question")) > 0),
    "route" TEXT NOT NULL CHECK(length(trim("route")) > 0),
    "hours" INTEGER NOT NULL,
    "terms" TEXT NOT NULL CHECK(json_valid("terms") AND json_type("terms") = 'array'),
    "fingerprint" TEXT NOT NULL CHECK(length(trim("fingerprint")) > 0),
    "rev" INTEGER NOT NULL CHECK(rev > 0)
);
CREATE INDEX IF NOT EXISTS "questions_route" ON "questions"("route", "question");
"""

    def __post_init__(self):
        self.question = check('question', self.question, str)
        self.route = check('route', self.route, str)
        self.hours = check('hours', self.hours, int)
        self.terms = check('terms', self.terms, list)
        self.fingerprint = check('fingerprint', self.fingerprint, str)
        self.rev = check('rev', self.rev, int)
        require(self.rev > 0, 'invalid_revision')

    def as_record(self):
        return asdict(self)

    def difference(self, previous):
        if previous is not None:
            require(previous[self.identity] == self.question, 'different_record')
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
            self.question,
            self.route,
            self.hours,
            encode(self.terms),
            self.fingerprint,
            self.rev,
        )
        db.execute('''
            INSERT INTO "questions" ("question", "route", "hours", "terms", "fingerprint", "rev")
            VALUES (?, ?, ?, ?, ?, ?)
            ON CONFLICT("question") DO UPDATE SET
                "route" = excluded."route",
                "hours" = excluded."hours",
                "terms" = excluded."terms",
                "fingerprint" = excluded."fingerprint",
                "rev" = excluded."rev"
        ''', parameters)

    @classmethod
    def unpack(cls, row):
        return cls(
            question=row['question'],
            route=row['route'],
            hours=row['hours'],
            terms=decode(row['terms']),
            fingerprint=row['fingerprint'],
            rev=row['rev'],
        ).as_record()

    @classmethod
    def find(cls, db, ref):
        row = db.execute(
            'SELECT * FROM "questions" WHERE "question" = ?', (ref,)
        ).fetchone()
        if row is None:
            return None
        return cls.unpack(row)

    @classmethod
    def scan(cls, db):
        cursor = db.execute('SELECT * FROM "questions" ORDER BY "question"')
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
        source = ' FROM "questions" WHERE ' + condition
        count = db.execute('SELECT COUNT(*)' + source, parameters).fetchone()[0]
        cursor = db.execute(
            'SELECT *' + source + ' ORDER BY "question" LIMIT ? OFFSET ?',
            parameters + [limit, offset],
        )
        items = [cls.unpack(row) for row in cursor]
        end = offset + len(items)
        return {'total': count, 'items': items, 'next': end if end < count else None}
