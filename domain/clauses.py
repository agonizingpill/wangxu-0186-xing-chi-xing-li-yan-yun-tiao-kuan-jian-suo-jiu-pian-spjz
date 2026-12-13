"""补偿条款的记录、数据约束与检索。"""
from dataclasses import dataclass, asdict, fields
from runtime.validation import check, require
from runtime.codec import decode, encode


@dataclass(slots=True)
class ClausesRecord:
    clause: str
    scope: str
    after_hours: int
    until_hours: int
    tags: list
    wording: str
    current: bool
    rev: int

    identity = 'clause'
    schema = """
CREATE TABLE IF NOT EXISTS "clauses" (
    "clause" TEXT NOT NULL PRIMARY KEY CHECK(length(trim("clause")) > 0),
    "scope" TEXT NOT NULL CHECK(length(trim("scope")) > 0),
    "after_hours" INTEGER NOT NULL,
    "until_hours" INTEGER NOT NULL,
    "tags" TEXT NOT NULL CHECK(json_valid("tags") AND json_type("tags") = 'array'),
    "wording" TEXT NOT NULL CHECK(length(trim("wording")) > 0),
    "current" INTEGER NOT NULL CHECK("current" IN (0, 1)),
    "rev" INTEGER NOT NULL CHECK(rev > 0)
);
CREATE INDEX IF NOT EXISTS "clauses_scope" ON "clauses"("scope", "clause");
CREATE INDEX IF NOT EXISTS "clauses_wording" ON "clauses"("wording", "clause");
"""

    def __post_init__(self):
        self.clause = check('clause', self.clause, str)
        self.scope = check('scope', self.scope, str)
        self.after_hours = check('after_hours', self.after_hours, int)
        self.until_hours = check('until_hours', self.until_hours, int)
        self.tags = check('tags', self.tags, list)
        self.wording = check('wording', self.wording, str)
        self.current = check('current', self.current, bool)
        self.rev = check('rev', self.rev, int)
        require(self.rev > 0, 'invalid_revision')

    def as_record(self):
        return asdict(self)

    def difference(self, previous):
        if previous is not None:
            require(previous[self.identity] == self.clause, 'different_record')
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
            self.clause,
            self.scope,
            self.after_hours,
            self.until_hours,
            encode(self.tags),
            self.wording,
            self.current,
            self.rev,
        )
        db.execute('''
            INSERT INTO "clauses" ("clause", "scope", "after_hours", "until_hours", "tags", "wording", "current", "rev")
            VALUES (?, ?, ?, ?, ?, ?, ?, ?)
            ON CONFLICT("clause") DO UPDATE SET
                "scope" = excluded."scope",
                "after_hours" = excluded."after_hours",
                "until_hours" = excluded."until_hours",
                "tags" = excluded."tags",
                "wording" = excluded."wording",
                "current" = excluded."current",
                "rev" = excluded."rev"
        ''', parameters)

    @classmethod
    def unpack(cls, row):
        return cls(
            clause=row['clause'],
            scope=row['scope'],
            after_hours=row['after_hours'],
            until_hours=row['until_hours'],
            tags=decode(row['tags']),
            wording=row['wording'],
            current=bool(row['current']),
            rev=row['rev'],
        ).as_record()

    @classmethod
    def find(cls, db, ref):
        row = db.execute(
            'SELECT * FROM "clauses" WHERE "clause" = ?', (ref,)
        ).fetchone()
        if row is None:
            return None
        return cls.unpack(row)

    @classmethod
    def scan(cls, db):
        cursor = db.execute('SELECT * FROM "clauses" ORDER BY "clause"')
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
        source = ' FROM "clauses" WHERE ' + condition
        count = db.execute('SELECT COUNT(*)' + source, parameters).fetchone()[0]
        cursor = db.execute(
            'SELECT *' + source + ' ORDER BY "clause" LIMIT ? OFFSET ?',
            parameters + [limit, offset],
        )
        items = [cls.unpack(row) for row in cursor]
        end = offset + len(items)
        return {'total': count, 'items': items, 'next': end if end < count else None}
