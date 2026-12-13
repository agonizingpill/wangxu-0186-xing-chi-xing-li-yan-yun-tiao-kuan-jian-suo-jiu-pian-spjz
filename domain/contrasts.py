"""难负例采纳的记录、数据约束与检索。"""
from dataclasses import dataclass, asdict, fields
from runtime.validation import check, require
from runtime.codec import decode, encode


@dataclass(slots=True)
class ContrastsRecord:
    verdict: str
    positive: str
    negative: str
    pos_rev: int
    neg_rev: int
    fingerprint: str
    rev: int

    identity = 'verdict'
    schema = """
CREATE TABLE IF NOT EXISTS "contrasts" (
    "verdict" TEXT NOT NULL PRIMARY KEY CHECK(length(trim("verdict")) > 0),
    "positive" TEXT NOT NULL CHECK(length(trim("positive")) > 0),
    "negative" TEXT NOT NULL CHECK(length(trim("negative")) > 0),
    "pos_rev" INTEGER NOT NULL,
    "neg_rev" INTEGER NOT NULL,
    "fingerprint" TEXT NOT NULL CHECK(length(trim("fingerprint")) > 0),
    "rev" INTEGER NOT NULL CHECK(rev > 0)
);

"""

    def __post_init__(self):
        self.verdict = check('verdict', self.verdict, str)
        self.positive = check('positive', self.positive, str)
        self.negative = check('negative', self.negative, str)
        self.pos_rev = check('pos_rev', self.pos_rev, int)
        self.neg_rev = check('neg_rev', self.neg_rev, int)
        self.fingerprint = check('fingerprint', self.fingerprint, str)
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
            self.positive,
            self.negative,
            self.pos_rev,
            self.neg_rev,
            self.fingerprint,
            self.rev,
        )
        db.execute('''
            INSERT INTO "contrasts" ("verdict", "positive", "negative", "pos_rev", "neg_rev", "fingerprint", "rev")
            VALUES (?, ?, ?, ?, ?, ?, ?)
            ON CONFLICT("verdict") DO UPDATE SET
                "positive" = excluded."positive",
                "negative" = excluded."negative",
                "pos_rev" = excluded."pos_rev",
                "neg_rev" = excluded."neg_rev",
                "fingerprint" = excluded."fingerprint",
                "rev" = excluded."rev"
        ''', parameters)

    @classmethod
    def unpack(cls, row):
        return cls(
            verdict=row['verdict'],
            positive=row['positive'],
            negative=row['negative'],
            pos_rev=row['pos_rev'],
            neg_rev=row['neg_rev'],
            fingerprint=row['fingerprint'],
            rev=row['rev'],
        ).as_record()

    @classmethod
    def find(cls, db, ref):
        row = db.execute(
            'SELECT * FROM "contrasts" WHERE "verdict" = ?', (ref,)
        ).fetchone()
        if row is None:
            return None
        return cls.unpack(row)

    @classmethod
    def scan(cls, db):
        cursor = db.execute('SELECT * FROM "contrasts" ORDER BY "verdict"')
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
        source = ' FROM "contrasts" WHERE ' + condition
        count = db.execute('SELECT COUNT(*)' + source, parameters).fetchone()[0]
        cursor = db.execute(
            'SELECT *' + source + ' ORDER BY "verdict" LIMIT ? OFFSET ?',
            parameters + [limit, offset],
        )
        items = [cls.unpack(row) for row in cursor]
        end = offset + len(items)
        return {'total': count, 'items': items, 'next': end if end < count else None}
