"""Generate the shared welcome menu and empty sections without tracker data."""
from pathlib import Path


SECTIONS = (
    ('work', 'Work Application Dashboard', 'Work%20Application%20Dashboard/index.html',
     '<rect x="3" y="7" width="26" height="20" rx="3"/><path d="M11 7V4h10v3M3 14q13 6 26 0M16 16v4"/>'),
    ('freelance', 'Freelance work', 'freelance.html',
     '<path d="M5 27l2-8L22 4q2-2 4 0l2 2q2 2 0 4L13 25zM7 19l6 6M19 7l6 6M19 27h9"/>'),
    ('property', 'Real estate management', 'real-estate.html',
     '<path d="M2 15L16 3l14 12M6 12v16h20V12M13 28V18h6v10"/>'),
    ('appointments', 'Private appointments', 'appointments.html',
     '<rect x="4" y="6" width="24" height="22" rx="3"/><path d="M10 3v6M22 3v6M4 13h24M11 20l4 4 7-7"/>'),
)


def home_pages():
    template = Path(__file__).with_name('index.template.html').read_text(encoding='utf-8')

    def page(title, content):
        return template.replace('@@TITLE@@', title).replace('@@CONTENT@@', content)

    pages = {}
    cards = []
    for key, title, url, drawing in SECTIONS:
        icon = (f'<span class="icon {key}"><svg viewBox="0 0 32 32" '
                f'aria-hidden="true">{drawing}</svg></span>')
        if key == 'work':
            subtitle = 'Applications, calendar and company research'
        elif key == 'property':
            subtitle = 'Properties, rent and expenses'
            pages[url] = Path(__file__).with_name('estate.html').read_text(encoding='utf-8')
        else:
            subtitle = 'Coming soon'
            pages[url] = page(title, f'''{icon}
    <p class="intro">{subtitle}</p>
    <h1>{title}</h1>
    <a class="back" href="index.html">← Back to home</a>''')
        cards.append(f'''<a class="tile" href="{url}">
        {icon}
        <span><strong>{title}</strong><small>{subtitle}</small></span>
        <svg class="arrow" viewBox="0 0 24 24" aria-hidden="true"><path d="M3 12h17m-7-7 7 7-7 7"/></svg>
      </a>''')
    menu = '\n      '.join(cards)
    pages['index.html'] = page('Personal assistant', f'''<p class="intro">Hi, I’m your assistant.</p>
    <h1>What would you like to do today?</h1>
    <nav aria-label="Dashboard sections">
      {menu}
    </nav>''')
    return pages
