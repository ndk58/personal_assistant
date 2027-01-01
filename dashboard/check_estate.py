"""Optional end-to-end checks with Playwright and Chromium, using temporary data."""
from pathlib import Path
from tempfile import TemporaryDirectory
from playwright.sync_api import expect, sync_playwright
from threading import Thread
from time import sleep
import socket
import uvicorn
from server import create_app


def check(page, root, url):
    errors = []
    page.on('pageerror', lambda error: errors.append(str(error)))
    page.on('dialog', lambda dialog: dialog.accept())
    page.set_default_timeout(3500)
    click = page.click
    fill = page.fill
    save = '#editor button[type=submit]'
    page.goto(url)
    click('[href="real-estate.html"]')
    page.evaluate("""() => {document.getElementById('month').value='2025-01';render()}""")
    click('#add')
    fill('#name', 'Example unit')
    fill('#rate0', '1200')
    click(save)
    page.wait_for_selector('#modal', state='hidden')
    assert '1,200.00 due' in page.inner_text('#properties')
    click('#rent')
    fill('#amount', '800')
    click(save)
    page.wait_for_selector('#modal', state='hidden')
    assert 'Partial' in page.inner_text('#properties')
    click('#expense')
    fill('#amount', '55.25')
    click(save)
    page.wait_for_selector('#modal', state='hidden')
    assert '744.75' in page.inner_text('#totals')
    click('#rent')
    fill('#date', '2025-02-02')
    fill('#amount', '400')
    click(save)
    page.wait_for_selector('#modal', state='hidden')
    assert '400.00' in page.inner_text('#totals')
    click('[data-property]')
    click('#another')
    fill('#rate1', '1250')
    click(save)
    page.wait_for_selector('#modal', state='hidden')
    assert '1,250.00 due' in page.inner_text('#properties')
    click('#prev')
    assert 'Paid' in page.inner_text('#properties')
    click('#year')
    assert '1,144.75' in page.inner_text('#period')
    click('#add')
    fill('#name', 'Second example')
    page.select_option('#code', 'JPY')
    fill('#rate0', '100000')
    click(save)
    page.wait_for_selector('#modal', state='hidden')
    assert 'Example unit' not in page.inner_text('#properties')
    page.select_option('#currency', 'EUR')
    page.evaluate('localStorage.clear()')
    page.reload()
    page.wait_for_selector('[data-property]')
    assert 'Example unit' in page.inner_text('#properties')
    page.set_viewport_size({'width': 360, 'height': 750})
    assert page.evaluate('document.documentElement.scrollWidth <= innerWidth')
    page.evaluate('window.showSaveFilePicker = undefined')
    with page.expect_download() as download:
        click('#backup')
    backup = root / 'sample.json'
    download.value.save_as(backup)
    page.goto((root / 'real-estate.html').as_uri())
    page.evaluate('(text) => localStorage.setItem(key, text)', backup.read_text())
    page.reload()
    assert page.is_disabled('#add')
    assert not page.is_disabled('#backup')
    page.evaluate("window.showSaveFilePicker = undefined")
    with page.expect_download() as downloaded:
        click('#backup')
    downloaded.value.save_as(backup)
    page.goto(url)
    click('[href="real-estate.html"]')
    page.wait_for_selector('[data-property]')
    page.evaluate('async () => {await commit({version:1, properties:[], entries:[]});render()}')
    assert 'Add your first property' in page.inner_text('#properties')
    page.set_input_files('#file', backup)
    page.wait_for_selector('[data-property]')
    assert 'Example unit' in page.inner_text('#properties')
    page.evaluate("""() => {document.getElementById('month').value='2025-01';render()}""")
    page.locator('tr').filter(has_text='Maintenance').get_by_text('Edit').click()
    fill('#amount', '100')
    click(save)
    page.wait_for_selector('#modal', state='hidden')
    assert '700.00' in page.inner_text('#totals')
    page.locator('tr').filter(has_text='Maintenance').get_by_text('Edit').click()
    click('#remove')
    page.wait_for_selector('#modal', state='hidden')
    assert 'Maintenance' not in page.inner_text('#entries')
    assert '800.00' in page.inner_text('#totals')
    click('[data-property]')
    assert not page.locator('#remove').count()
    click('#cancel')
    page.set_input_files('#file', {'name': 'invalid.json', 'mimeType': 'application/json',
                                   'buffer': b'{"version":1,"properties":[],"entries":[{}]}'})
    expect(page.locator('#file')).to_have_value('')
    assert 'Example unit' in page.inner_text('#properties')
    page.set_viewport_size({'width': 1280, 'height': 850})
    page.goto(url)
    click('a.tile:first-child')
    click('#new-job')
    fill('[name=employer]', 'Example')
    fill('[name=position]', 'Example editor')
    with page.expect_navigation():
        click('#job-form button[type=submit]')
    click('[data-update=A001]')
    page.select_option('#job-stage select', 'Rejected')
    with page.expect_navigation():
        click('#job-form button[type=submit]')
    assert 'Rejected' in page.inner_text('#application-table')
    assert page.locator('.event.rejection').count()==1
    assert not errors, errors


if __name__ == '__main__':
    with TemporaryDirectory() as tmp, sync_playwright() as pw:
        app = create_app(Path(tmp))
        with socket.socket() as sock:
            sock.bind(('127.0.0.1', 0))
            server = uvicorn.Server(uvicorn.Config(app, log_level='error'))
            thread = Thread(target=server.run, kwargs={'sockets':[sock]}, daemon=True)
            thread.start()
            for _ in range(100):
                if server.started:
                    break
                sleep(.05)
            browser = pw.chromium.launch()
            try:
                check(browser.new_page(), Path(tmp) / 'work/personal/dashboard',
                      f'http://127.0.0.1:{sock.getsockname()[1]}/')
            finally:
                browser.close()
                server.should_exit = True
                thread.join(5)
                app.state.store.engine.dispose()
        print('Property dashboard browser checks passed')
