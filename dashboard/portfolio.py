"""One private, versioned real estate ledger per assistant installation."""
import sqlite3
from contextlib import closing
from datetime import date, datetime, timezone
from pathlib import Path
from typing import Annotated, Literal

from workdb import migrate as migrate_work
from pydantic import BaseModel, ConfigDict, Field, model_validator
from sqlalchemy import (Column, ForeignKey, Integer, MetaData, String, Table,
                        URL, create_engine, event, select)

Id = Annotated[str, Field(pattern=r'^[A-Za-z0-9-]{1,128}$')]
Month = Annotated[str, Field(pattern=r'^[1-9][0-9]{3}-(0[1-9]|1[0-2])$')]
MAX_AMOUNT = 2**53 - 1


class Record(BaseModel):
    model_config = ConfigDict(extra='forbid', strict=True)


class Rate(Record):
    from_: Month = Field(alias='from')
    amount: int = Field(ge=0, le=MAX_AMOUNT)


class Property(Record):
    id: Id
    name: str = Field(min_length=1, max_length=100, pattern=r'\S')
    address: str = Field(max_length=300)
    currency: Literal['EUR','GBP','USD','JPY','CHF','CAD','AUD','INR','NZD',
                      'SGD','PLN','SEK','NOK','DKK','CZK','BRL']
    rents: list[Rate] = Field(min_length=1)


class Entry(Record):
    id: Id
    property: Id
    date: str = Field(pattern=r'^[1-9][0-9]{3}-[0-9]{2}-[0-9]{2}$')
    amount: int = Field(gt=0, le=MAX_AMOUNT)
    note: str = Field(max_length=500)


class Rent(Entry):
    type: Literal['rent']
    period: Month


class Expense(Entry):
    type: Literal['expense']
    category: Literal['Maintenance', 'Utilities', 'Insurance', 'Property tax',
                      'Management', 'Mortgage payment', 'Association fees', 'Other']


class Portfolio(Record):
    version: Literal[1]
    properties: list[Property]
    entries: list[Annotated[Rent | Expense, Field(discriminator='type')]]

    @model_validator(mode='after')
    def consistent(self):
        ids = {p.id for p in self.properties}
        if len(ids) != len(self.properties):
            raise ValueError('Duplicate property')
        for p in self.properties:
            months = [r.from_ for r in p.rents]
            if months != sorted(set(months)):
                raise ValueError('Rent dates must be unique and ordered')
        seen = ids.copy()
        for e in self.entries:
            date.fromisoformat(e.date)
            if e.property not in ids or e.id in seen:
                raise ValueError('Invalid transaction reference')
            seen.add(e.id)
        return self


schema = MetaData()
state = Table('portfolio_state', schema, Column('revision', Integer, nullable=False))
properties = Table('properties', schema, Column('id', String, primary_key=True),
                   Column('name', String, nullable=False), Column('address', String),
                   Column('currency', String, nullable=False))
rates = Table('rent_schedule', schema,
              Column('property', ForeignKey('properties.id'), primary_key=True),
              Column('from', String, primary_key=True), Column('amount', Integer, nullable=False))
entries = Table('transactions', schema, Column('id', String, primary_key=True),
                Column('property', ForeignKey('properties.id'), nullable=False),
                Column('date', String, nullable=False), Column('type', String, nullable=False),
                Column('amount', Integer, nullable=False), Column('note', String),
                Column('period', String), Column('category', String))


def initial_schema(conn):
    schema.create_all(conn)
    conn.execute(state.insert().values(revision=0))


MIGRATIONS = (initial_schema, migrate_work)


class Conflict(Exception):
    """The client edited an older revision."""


class Ledger:
    def __init__(self, data: Path):
        self.path = data / 'database/assistant.sqlite'
        self.backups = data / 'backups/real-estate'
        for folder in (self.path.parent, self.backups):
            folder.mkdir(mode=0o700, parents=True, exist_ok=True)
        self.path.touch(mode=0o600, exist_ok=True)
        self.engine = create_engine(URL.create('sqlite', database=str(self.path)))

        @event.listens_for(self.engine, 'connect')
        def configure(db, _):
            db.execute('PRAGMA foreign_keys=ON')

        with self.engine.begin() as conn:
            conn.exec_driver_sql('BEGIN IMMEDIATE')
            version = conn.exec_driver_sql('PRAGMA user_version').scalar_one()
            if version > len(MIGRATIONS):
                raise RuntimeError('This database needs a newer dashboard')
            if version == 0 and conn.exec_driver_sql(
                    "SELECT name FROM sqlite_master WHERE type='table'").first():
                raise RuntimeError('Refusing to initialize an unrelated database')
            if 0 < version < len(MIGRATIONS):
                self.backup('migration')
            for n, migration in enumerate(MIGRATIONS[version:], version+1):
                migration(conn)
                conn.exec_driver_sql(f'PRAGMA user_version={n}')

    def backup(self, prefix='before-save'):
        # The writer holds a reserved lock. A separate reader sees the last commit.
        stamp = datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%S%fZ')
        target = self.backups / f'{prefix}-{stamp}.sqlite'
        temp = target.with_suffix('.tmp')
        temp.touch(mode=0o600, exist_ok=False)
        try:
            with closing(sqlite3.connect(self.path)) as src, closing(sqlite3.connect(temp)) as dst:
                src.backup(dst)
                if dst.execute('PRAGMA quick_check').fetchone() != ('ok',):
                    raise RuntimeError('Backup integrity check failed')
            temp.replace(target)
        finally:
            temp.unlink(missing_ok=True)
        if prefix in ('before-save','work'):
            for old in sorted(self.backups.glob(f'{prefix}-*.sqlite'))[:-30]:
                old.unlink(missing_ok=True)
        return target

    def read(self):
        with self.engine.begin() as conn:
            conn.exec_driver_sql('BEGIN')
            revision = conn.execute(select(state.c.revision)).scalar_one()
            units = {p.id: dict(p._mapping, rents=[]) for p in conn.execute(select(properties))}
            for r in conn.execute(select(rates).order_by(rates.c['from'])).mappings():
                units[r['property']]['rents'].append({'from': r['from'], 'amount': r['amount']})
            rows = [{k: v for k, v in row.items() if v is not None}
                    for row in conn.execute(select(entries)).mappings()]
        portfolio = Portfolio(version=1, properties=list(units.values()), entries=rows)
        return dict(revision=revision, portfolio=portfolio.model_dump(by_alias=True))

    def save(self, data: Portfolio, revision: int):
        # The UI and JSON restore both submit a complete, validated snapshot.
        with self.engine.begin() as conn:
            conn.exec_driver_sql('BEGIN IMMEDIATE')
            if revision != conn.execute(select(state.c.revision)).scalar_one():
                raise Conflict
            self.backup()
            for table in (entries, rates, properties):
                conn.execute(table.delete())
            for p in data.properties:
                conn.execute(properties.insert(), p.model_dump(exclude={'rents'}))
                conn.execute(rates.insert(), [dict(property=p.id, **r.model_dump(by_alias=True))
                                              for r in p.rents])
            for e in data.entries:
                conn.execute(entries.insert(), e.model_dump())
            conn.execute(state.update().values(revision=revision+1))
        return revision+1
