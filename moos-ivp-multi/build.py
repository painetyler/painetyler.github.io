#!/usr/bin/env python3
"""Build the MOOS-IvP-Multi page (index.html) and its two-page PDF from content.json.

Run it inside the moos-ivp-multi folder (next to content.json, img/ and gifs/):

    python3 build.py              # writes index.html and MOOS-IvP-Multi_summary.pdf
    python3 build.py --html-only  # writes index.html only

Edit the text in content.json, not here. Text fields may contain simple HTML such as
<b>bold</b>, <i>italic</i> and <a href="...">links</a>; write a literal & as &amp;.

The PDF is made with WeasyPrint, which needs no web browser. On a Mac with Homebrew:
    brew install weasyprint
"""
import html, json, re, shutil, subprocess, sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
CONTENT = HERE / 'content.json'
INDEX = HERE / 'index.html'
PRINT_PAGE = HERE / '_print.html'      # temporary; deleted after the PDF is made
E = html.escape

# ---------------------------------------------------------------- styles
CSS_COMMON = """
* { box-sizing: border-box; }
body { margin: 0; background: #ffffff; color: #111; font-family: Arial, "Liberation Sans", Helvetica, sans-serif; }
a { color: #1a4f9c; }
h1 { font-size: 2.0em; margin: 0; color: #0b2a5b; }
.subtitle { font-size: 1.15em; font-style: italic; color: #1a4f9c; margin: 0.15em 0 0.35em 0; }
.author { font-size: 0.92em; color: #333; margin-bottom: 0.4em; }
hr.rule { border: 0; border-top: 2px solid #0b2a5b; margin: 0.35em 0 0.6em 0; }
h2 { font-size: 1.12em; color: #0b2a5b; margin: 0.9em 0 0.35em 0; border-bottom: 1px solid #b9c3d3; padding-bottom: 2px; }
.intro p { margin: 0 0 0.5em 0; }
.caption { font-size: 0.82em; color: #444; font-style: italic; margin-top: 2px; }
table.ver { border-collapse: collapse; width: 100%; margin: 0.15em 0 0.3em 0; }
table.ver td { border: 1px solid #b9c3d3; padding: 3px 6px; vertical-align: top; }
table.ver td.vname { white-space: nowrap; font-weight: bold; background: #eef2f8; }
ul.metrics { margin: 0.2em 0 0.2em 0; padding-left: 1.2em; }
ul.metrics li { margin: 0.1em 0; }
table.cap { border-collapse: collapse; width: 100%; }
table.cap td { border: 1px solid #b9c3d3; padding: 5px 7px; vertical-align: top; }
table.cap tr.group td { background: #dfe7f3; border-color: #9fb0c9; }
.gtitle { font-weight: bold; color: #0b2a5b; font-size: 1.05em; }
.gchal { font-style: italic; color: #333; }
td.thumb { text-align: center; background: #fafafa; }
td.thumb img { display: block; margin: 0 auto; border: 1px solid #888; }
.capname { font-weight: bold; color: #0b2a5b; }
.mods { font-family: "Liberation Mono", "Courier New", monospace; color: #555; font-size: 0.86em; display: block; margin: 1px 0 3px 0; }
.modnote { font-family: Arial, "Liberation Sans", Helvetica, sans-serif; font-style: italic; }
td.status { text-align: center; white-space: nowrap; }
.tag { display: inline-block; border: 1px solid #555; padding: 0 5px; font-weight: bold; font-size: 0.9em; }
.tag.v2 { color: #0070C0; border-color: #0070C0; }
.missions { margin-top: 3px; color: #234; }
.tlo { margin-top: 0.7em; padding: 6px 8px; border: 1px solid #b9c3d3; background: #f4f7fb; }
"""

CSS_WEB = """
body { font-size: 15px; line-height: 1.45; }
.page { max-width: 980px; margin: 0 auto; padding: 22px 18px 40px 18px; }
td.thumb { width: 270px; }
td.thumb img { width: 250px; max-width: 100%; height: auto; }
td.status { width: 92px; }
.pdflink { font-size: 0.92em; margin: 0.2em 0 0.4em 0; }
.gifnote { font-size: 0.82em; color: #555; }
@media (max-width: 760px) {
  table.cap, table.cap tbody, table.cap tr, table.cap td { display: block; width: 100%; }
  table.cap tr { border: 1px solid #b9c3d3; margin-bottom: 8px; }
  table.cap td { border: 0; }
  td.thumb { width: 100%; }
  td.thumb img { width: 100%; max-width: 420px; }
  td.status { text-align: left; }
  table.ver td { display: block; width: 100%; border-top: 0; }
  table.ver tr:first-child td:first-child { border-top: 1px solid #b9c3d3; }
}
"""

# Print layout for the PDF. If an edit pushes the PDF to a third page, the easiest
# knobs are the body font-size and the thumbnail width (td.thumb img) below.
CSS_PRINT = """
@page { size: Letter; margin: 0.45in 0.5in 0.45in 0.5in; }
html { -webkit-print-color-adjust: exact; print-color-adjust: exact; }
body { font-size: 8.7pt; line-height: 1.25; }
h1 { font-size: 19pt; }
.subtitle { font-size: 11pt; }
.author { font-size: 8.4pt; }
h2 { font-size: 10pt; margin: 0.55em 0 0.25em 0; }
td.thumb { width: 1.42in; padding: 3px; }
td.thumb img { width: 1.32in; height: auto; }
td.status { width: 0.45in; padding-left: 2px !important; padding-right: 2px !important; }
.missions { font-size: 8.2pt; margin-top: 2px; }
table.cap td { padding: 4px 6px; }
table.cap tr { break-inside: avoid; page-break-inside: avoid; }
tr.group { break-after: avoid; page-break-after: avoid; }
tbody.grp { break-inside: avoid; page-break-inside: avoid; }
.mods { font-size: 7.6pt; }
.tlo { break-inside: avoid; }
.intro p { margin: 0 0 0.45em 0; }
a { color: #1a4f9c; text-decoration: none; }
"""


# ---------------------------------------------------------------- page
def thumb(row, web):
    key, alt = row['image'], E(row['name'])
    png = f'img/{key}.png'
    if web and row.get('has_gif'):
        return (f'<a href="gifs/{key}.gif" title="Open full size"><img src="gifs/{key}.gif" alt="{alt}" '
                f'loading="lazy" onerror="this.onerror=null;this.src=\'{png}\'"></a>')
    return f'<img src="{png}" alt="{alt}">'


def render(c, web):
    o = ['<!doctype html><html lang="en"><head><meta charset="utf-8">',
         '<meta name="viewport" content="width=device-width, initial-scale=1">',
         f'<title>{E(c["page_title"])}</title>',
         '<style>' + CSS_COMMON + (CSS_WEB if web else CSS_PRINT) + '</style></head><body><div class="page">',
         f'<h1>{c["title"]}</h1><div class="subtitle">{c["subtitle"]}</div><div class="author">{c["author"]}</div>']
    if web:
        pdf = E(c['pdf_filename'])
        o.append(f'<div class="pdflink"><a href="{E(c["home_link"]["href"])}">{c["home_link"]["text"]}</a> '
                 f'&nbsp;|&nbsp; <a href="{pdf}" download="{pdf}"><b>{c["pdf_link_text"]}</b></a></div>')
    o.append('<hr class="rule">')
    o.append(f'<div class="intro"><p>{c["intro"]}</p></div>')
    o.append('<table class="ver">' + ''.join(
        f'<tr><td class="vname">{v["name"]} <span style="font-weight:normal">({v["dates"]})</span></td>'
        f'<td>{v["text"]}</td></tr>' for v in c['versions']) + '</table>')
    o.append('<h2>At a glance</h2><ul class="metrics">' +
             ''.join(f'<li>{m}</li>' for m in c['at_a_glance']) + '</ul>')
    o.append(f'<h2>{c["capabilities_heading"]}</h2>')
    if web:
        o.append(f'<div class="gifnote">{c["image_note_web"]}</div>')
    else:
        o.append(f'<div class="caption" style="margin-bottom:3px">{c["image_note_pdf"]}</div>')
    o.append('<table class="cap">')
    for g in c['groups']:
        o.append(f'<tbody class="grp"><tr class="group"><td colspan="3"><span class="gtitle">{g["title"]}</span> '
                 f'&nbsp; <span class="gchal">{c["problems_label"]} {g["problems"]}</span></td></tr>')
        for r in g['rows']:
            note = f' {r["module_note"]}' if r.get('module_note') else ''
            tag_cls = 'tag v2' if r['version'] == 'V2' else 'tag'
            missions = ' · '.join(r.get('missions', []))
            o.append(f'<tr><td class="thumb">{thumb(r, web)}</td>'
                     f'<td><span class="capname">{r["name"]}</span>'
                     f'<span class="mods">{E(r["modules"])}<span class="modnote">{note}</span></span>'
                     f'{r["description"]}'
                     + (f'<div class="missions"><b>{c["missions_label"]}</b> {missions}</div>' if missions else '')
                     + f'</td><td class="status"><span class="{tag_cls}">{E(r["version"])}</span></td></tr>')
        o.append('</tbody>')
    o.append('</table>')
    o.append(f'<div class="tlo">{c["footer"]}</div>')
    o.append('</div></body></html>\n')
    return '\n'.join(o)


# ---------------------------------------------------------------- PDF
def make_pdf(page, pdf):
    """Print the page to PDF with WeasyPrint (no browser needed)."""
    try:
        from weasyprint import HTML
        HTML(filename=str(page), base_url=str(HERE)).write_pdf(str(pdf))
        return 'WeasyPrint'
    except (ImportError, OSError):
        pass   # not installed for this Python, or its libraries not found: try the command-line tool
    exe = shutil.which('weasyprint')
    for p in ('/opt/homebrew/bin/weasyprint', '/usr/local/bin/weasyprint'):
        if not exe and Path(p).exists():
            exe = p
    if not exe:
        sys.exit('WeasyPrint is needed to make the PDF. On a Mac with Homebrew:\n'
                 '    brew install weasyprint\n'
                 'then run this script again (or use --html-only to skip the PDF).')
    r = subprocess.run([exe, '--base-url', str(HERE), str(page), str(pdf)], capture_output=True, text=True)
    if r.returncode != 0 or not pdf.exists():
        sys.exit('WeasyPrint could not write the PDF:\n' + (r.stderr or r.stdout)[-1500:])
    return 'WeasyPrint'


def page_count(pdf):
    try:
        from pypdf import PdfReader
        return len(PdfReader(str(pdf)).pages)
    except Exception:
        n = len(re.findall(rb'/Type\s*/Page[^s]', pdf.read_bytes()))
        return n or None


# ---------------------------------------------------------------- main
def main():
    content = json.loads(CONTENT.read_text(encoding='utf-8'))
    INDEX.write_text(render(content, web=True), encoding='utf-8')
    print(f'wrote {INDEX.name}')
    if '--html-only' in sys.argv:
        return
    missing = [f'img/{r["image"]}.png' for g in content['groups'] for r in g['rows']
               if not (HERE / 'img' / f'{r["image"]}.png').exists()]
    if missing:
        print('warning: missing images for the PDF: ' + ', '.join(missing))
    pdf = HERE / content['pdf_filename']
    PRINT_PAGE.write_text(render(content, web=False), encoding='utf-8')
    try:
        if pdf.exists():
            pdf.unlink()
        how = make_pdf(PRINT_PAGE, pdf)
    finally:
        PRINT_PAGE.unlink(missing_ok=True)
    n = page_count(pdf)
    print(f'wrote {pdf.name} ({n if n else "?"} pages, printed with {how})')
    if n and n > 2:
        print('note: the PDF is longer than two pages; shorten some text in content.json or '
              'reduce the body font-size in CSS_PRINT in build.py')


if __name__ == '__main__':
    main()
