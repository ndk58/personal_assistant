"""Explicitly reconcile authorized tracker or company edits with a migrated database."""
import argparse
import json
from pathlib import Path
from build import refresh
from knowledge import digest
from portfolio import Ledger
from tracker import read_tracker, web_url
from workdb import (catalog, connection, dashboard_data, event_date, put_company,
                    record, remember, state)


def reconcile(work, source, expected):
    work = work.resolve()
    folder = work/'personal/dashboard/Work Application Dashboard'
    tracker = work/'personal/applications/Application_Tracker.md'
    store = Ledger(work.parent)
    try:
        with connection(work, True) as db:
            if state(db,'revision') != str(expected):
                raise ValueError('Check the current work revision before importing')
            store.backup('work')
            if source=='companies':
                known = {c['slug']:c for c in catalog(db)}
                for c in json.loads((folder/'companies.json').read_text()):
                    # Only the user-editable fields are imported. Keep DB identities and paths.
                    obj = known[c['slug']]
                    for field in ('positionCountries','positionRegion','rating'):
                        if field in c:
                            obj[field]=c[field]
                    if 'rating' in obj:
                        web_url(obj['rating']['url'])
                        if obj['rating']['platform'] not in ('Kununu','Glassdoor'):
                            raise ValueError('Unexpected review platform')
                    put_company(db,obj)
            else:
                config = folder/'settings.json'
                settings = json.loads(config.read_text()) if config.exists() else {}
                old = dashboard_data(db)
                settings.setdefault('countries',{})
                for row in old['applications']:
                    settings['countries'].setdefault(row['id'],row['country'])
                updated, data = read_tracker(tracker,settings,catalog(db))
                for kind in ('applications','outreach'):
                    if {r['id'] for r in old[kind]} - {r['id'] for r in data[kind]}:
                        raise ValueError('Refusing to remove historical records')
                existing = {r['id']:r for r in old['applications']}
                for r in data['applications']:
                    if r['id'] not in existing:
                        record(db,r)
                        continue
                    if r['slug']!=existing[r['id']]['slug']:
                        raise ValueError('Resolve employer alias before changing company identity')
                    db.execute("""UPDATE vacancies SET employer=:employer, position=:position,
                                 location=:location, country=:country, url=:url WHERE id=:id""",r)
                    db.execute("UPDATE applications SET applied=:date,status=:status WHERE id=:id",r)
                    if r['status']!=existing[r['id']]['status']:
                        db.execute('INSERT INTO status_history(application_id,status,event_date) VALUES(?,?,?)',
                                   (r['id'],r['status'],event_date(r['status'])))
                for r in data['outreach']:
                    db.execute('INSERT OR REPLACE INTO outreach VALUES(:id,:date,:employer,:position,:status)',r)
                remember(db,'updated',updated)
                remember(db,'tracker_hash',digest(tracker.read_bytes()))
            remember(db,'revision',str(expected+1))
        refresh(work)
    finally:
        store.engine.dispose()


if __name__=='__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('source',choices=['tracker','companies'])
    parser.add_argument('--revision',required=True,type=int)
    parser.add_argument('--data',type=Path,default=Path(__file__).resolve().parents[2]/'personal_data')
    args=parser.parse_args()
    reconcile(args.data/'work',args.source,args.revision)
