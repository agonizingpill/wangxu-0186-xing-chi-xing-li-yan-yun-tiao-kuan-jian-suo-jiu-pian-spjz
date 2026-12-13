"""坐席复核的记录、数据约束与检索。"""
from dataclasses import dataclass, asdict, fields
from runtime.validation import check, require
from runtime.codec import decode, encode


@dataclass(slots=True)
class VerdictsRecord:
    verdict: str
    answer: str
    correct: str
    excluded: list
    reason: str
    rev: int

    identity = 'verdict'
    schema = """
CREATE TABLE IF NOT EXISTS "verdicts" (
    "verdict" TEXT NOT NULL PRIMARY KEY CHECK(length(trim("verdict")) > 0),
    "answer" TEXT NOT NULL CHECK(length(trim("answer")) > 0),
    "correct" TEXT NOT NULL CHECK(length(trim("correct")) > 0),
    "excluded" TEXT NOT NULL CHECK(json_valid("excluded") AND json_type("excluded") = 'array'),
    "reason" TEXT NOT NULL CHECK(length(trim("reason")) > 0),
    "rev" INTEGER NOT NULL CHECK(rev > 0)
);
CREATE INDEX IF NOT EXISTS "verdicts_answer" ON "verdicts"("answer", "verdict");
CREATE INDEX IF NOT EXISTS "verdicts_correct" ON "verdicts"("correct", "verdict");
CREATE INDEX IF NOT EXISTS "verdicts_reason" ON "verdicts"("reason", "verdict");
"""

    def __post_init__(self):
        self.verdict = check('verdict', self.verdict, str)
        self.answer = check('answer', self.answer, str)
        self.correct = check('correct', self.correct, str)
        self.excluded = check('excluded', self.excluded, list)
        self.reason = check('reason', self.reason, str)
        self.rev = check('rev', self.rev, int)
        require(self.rev > 0, 'invalid_revision')

    def as_record(self):
        return asdict(self)

    def difference(self, previous):
        if previous is not None:
            require(previous[self.identity] == self.verdict, 'different_record')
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
            self.verdict,
            self.answer,
            self.correct,
            encode(self.excluded),
            self.reason,
            self.rev,
        )
        db.execute('''
            INSERT INTO "verdicts" ("verdict", "answer", "correct", "excluded", "reason", "rev")
            VALUES (?, ?, ?, ?, ?, ?)
            ON CONFLICT("verdict") DO UPDATE SET
                "answer" = excluded."answer",
                "correct" = excluded."correct",
                "excluded" = excluded."excluded",
                "reason" = excluded."reason",
                "rev" = excluded."rev"
        ''', parameters)

    @classmethod
    def unpack(cls, row):
        return cls(
            verdict=row['verdict'],
            answer=row['answer'],
            correct=row['correct'],
            excluded=decode(row['excluded']),
            reason=row['reason'],
            rev=row['rev'],
        ).as_record()

    @classmethod
    def find(cls, db, ref):
        row = db.execute(
            'SELECT * FROM "verdicts" WHERE "verdict" = ?', (ref,)
        ).fetchone()
        if row is None:
            return None
        return cls.unpack(row)

    @classmethod
    def scan(cls, db):
        cursor = db.execute('SELECT * FROM "verdicts" ORDER BY "verdict"')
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
        source = ' FROM "verdicts" WHERE ' + condition
        count = db.execute('SELECT COUNT(*)' + source, parameters).fetchone()[0]
        cursor = db.execute(
            'SELECT *' + source + ' ORDER BY "verdict" LIMIT ? OFFSET ?',
            parameters + [limit, offset],
        )
        items = [cls.unpack(row) for row in cursor]
        end = offset + len(items)
        return {'total': count, 'items': items, 'next': end if end < count else None}
