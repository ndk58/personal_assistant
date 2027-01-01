"""Validated, local-only work mutations. Never submits applications externally."""
from datetime import date as EventDate
import json
from threading import Lock
from typing import Literal

from fastapi import Header, HTTPException
from pydantic import BaseModel, ConfigDict, Field

from build import refresh
from portfolio import Conflict
from tracker import slugify, web_url
import workdb


class Submission(BaseModel):
    model_config = ConfigDict(extra='forbid', str_strip_whitespace=True)
    date: EventDate
    employer: str = Field(min_length=1,max_length=200)
    position: str = Field(min_length=1,max_length=300)
    location: str = Field(max_length=250, default='')
    country: str = Field(default='',pattern='^([A-Z]{2}|EMEA)?$')
    url: str = Field(max_length=2048,default='')


class Status(BaseModel):
    model_config = ConfigDict(extra='forbid')
    status: Literal['Awaiting response','Interview scheduled','Interview completed',
                    'Assessment scheduled','Assessment completed','Offer received',
                    'Offer accepted','Offer declined','Withdrawn','Rejected']
    date: EventDate | None = None


def install(app, work, store):
    lock = Lock()

    def update(revision, item, key=None):
        with lock:
            try:
                if key is None:
                    if any('\n' in value or '\r' in value for value in item.values()):
                        raise ValueError('Use one line per field')
                    if item['url']:
                        web_url(item['url'])
                    config = work/'personal/dashboard/Work Application Dashboard/settings.json'
                    aliases = json.loads(config.read_text()).get('aliases',{}) if config.exists() else {}
                    item['slug'] = aliases.get(item['employer'],slugify(item['employer']))
                    with workdb.connection(work) as db:
                        company = db.execute('SELECT name FROM companies WHERE slug=?',(item['slug'],)).fetchone()
                        if company and item['employer'] not in aliases and company[0].casefold()!=item['employer'].casefold():
                            raise ValueError('Name matches an existing slug. Check the company alias first.')
                elif item['status'].endswith('scheduled') and not item['date']:
                    raise ValueError('Choose the scheduled date')
                key = workdb.change(store, work, revision, item, key)
            except Conflict:
                raise HTTPException(409,'Work records changed. Reload this page before editing.')
            except ValueError as exc:
                raise HTTPException(422,str(exc))
            try:
                refresh(work)
            except Exception:
                raise HTTPException(500,'Saved to SQLite. Rebuild the dashboard before continuing.')
            return {'id':key,'revision':revision+1}

    @app.get('/api/work')
    def current():
        with workdb.connection(work) as db:
            return dict(revision=int(workdb.state(db,'revision')),**workdb.dashboard_data(db))

    @app.post('/api/work/applications')
    def submit(request: Submission, if_match: int = Header()):
        return update(if_match,request.model_dump(mode='json'))

    @app.post('/api/work/applications/{key}/status')
    def status(key: str, request: Status, if_match: int = Header()):
        return update(if_match,request.model_dump(mode='json'),key)
