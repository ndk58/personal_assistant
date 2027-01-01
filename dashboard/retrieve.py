"""Local document retrieval for agents. Output can contain private text."""
import argparse
import json
from pathlib import Path
from knowledge import search, read_section
from workdb import connection, index_reports, catalog


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--data',type=Path,default=Path(__file__).resolve().parents[2]/'personal_data')
    commands = parser.add_subparsers(dest='operation',required=True)
    commands.add_parser('index',help='Reindex changed Markdown and remove stale paths')
    commands.add_parser('manifest',help='List document hashes and paths')
    query = commands.add_parser('search',help='Rank sections by keywords')
    query.add_argument('terms')
    query.add_argument('--limit',type=int,default=8)
    read = commands.add_parser('read',help='Read a verified section from disk')
    read.add_argument('path')
    read.add_argument('sha256')
    args = parser.parse_args()
    work = args.data.resolve()/'work'
    with connection(work,args.operation=='index') as db:
        if args.operation=='index':
            result = index_reports(db, work, catalog(db))
        elif args.operation=='manifest':
            result = [dict(r) for r in db.execute('SELECT * FROM documents ORDER BY path')]
        elif args.operation=='search':
            result = search(db,args.terms,args.limit)
        else:
            print(read_section(db,work,args.path,args.sha256),end='')
            return
        print(json.dumps(result,ensure_ascii=False,indent=2))


if __name__ == '__main__':
    main()
