"""Serve the private dashboard on loopback only."""
import argparse
import os
from pathlib import Path

import uvicorn
from fastapi import FastAPI, Header, HTTPException, Request
from fastapi.responses import FileResponse, RedirectResponse, Response
from starlette.middleware.trustedhost import TrustedHostMiddleware

from build import refresh
import jobs
from portfolio import Ledger, Portfolio, Conflict

HOME = '/work/personal/dashboard/'
DEFAULT_DATA = Path(__file__).resolve().parents[2] / 'personal_data'


def create_app(data):
    data = Path(data).resolve()
    if data.is_relative_to(Path(__file__).resolve().parents[1]):
        raise ValueError('Choose a private data directory outside the shared repository')
    work = data / 'work'
    (work / 'company').mkdir(parents=True, exist_ok=True)
    store = Ledger(data)
    refresh(work)
    app = FastAPI(docs_url=None, redoc_url=None, openapi_url=None)
    app.state.store = store
    jobs.install(app, work, store)

    @app.middleware('http')
    async def local_only(request: Request, call_next):
        origin = request.headers.get('origin')
        if origin and origin != str(request.base_url).rstrip('/'):
            return Response(status_code=403)
        if request.method != 'GET' and request.headers.get('x-dashboard') != '1':
            return Response(status_code=403)
        response = await call_next(request)
        response.headers.update({'Cache-Control': 'no-store', 'X-Frame-Options': 'DENY',
                                 'X-Content-Type-Options': 'nosniff', 'Referrer-Policy': 'no-referrer'})
        return response

    app.add_middleware(TrustedHostMiddleware, allowed_hosts=['localhost', '127.0.0.1'])

    @app.get('/')
    def home():
        return RedirectResponse(HOME+'index.html')

    @app.get('/api/portfolio')
    def read():
        return store.read()

    @app.put('/api/portfolio')
    def save(portfolio: Portfolio, if_match: int = Header()):
        try:
            return {'revision': store.save(portfolio, if_match)}
        except Conflict:
            raise HTTPException(409, 'Another tab saved changes. Reload before editing.')

    @app.get('/work/{path:path}')
    def page(path: str):
        file = work / path
        allowed = (
            file.parent == work / 'personal/dashboard' and file.name in
            {'index.html','real-estate.html','appointments.html','freelance.html'}
            or file.parent == work / 'personal/dashboard/Work Application Dashboard'
            and file.name in {'index.html','kununu.png','glassdoor.png'}
            or file.parent == work / 'personal/dashboard/Work Application Dashboard/flags'
            and file.suffix == '.png'
            or file.parent.parent == work / 'company' and file.name.endswith('-research.html'))
        if not allowed or file.resolve() != file or not file.is_file():
            raise HTTPException(404)
        response = FileResponse(file)
        if file.parent.parent == work / 'company':
            response.headers['Content-Security-Policy'] = "default-src 'none'; style-src 'unsafe-inline'; img-src 'self' data:; base-uri 'none'; form-action 'none'"
        return response

    return app


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--data', type=Path, default=DEFAULT_DATA)
    parser.add_argument('--port', type=int, default=8765)
    args = parser.parse_args()
    os.umask(0o077)
    uvicorn.run(create_app(args.data), host='127.0.0.1', port=args.port,
                access_log=False, proxy_headers=False)
