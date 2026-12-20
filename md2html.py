"""Convert a Markdown paper with TeX math ($...$, $$...$$) to an HTML page rendered by MathJax.

Usage: python md2html.py PAPER.md PAPER.html

Math and fenced code are protected from the Markdown processor before conversion.
Requires the "markdown" package (pip install markdown). MathJax is loaded from a CDN.
"""
import re, sys, markdown

src, dst = sys.argv[1], sys.argv[2]
text = open(src, encoding='utf-8').read()

# Protect code blocks first, then math, from the Markdown processor.
store = []
def keep(m):
    store.append(m.group(0))
    return f'@@M{len(store)-1}@@'

parts = re.split(r'(```.*?```)', text, flags=re.S)
out = []
for p in parts:
    if p.startswith('```'):
        out.append(p)
        continue
    p = re.sub(r'\$\$.*?\$\$', keep, p, flags=re.S)
    p = re.sub(r'(?<![\\$])\$[^$\n]+?\$', keep, p)
    out.append(p)
text = ''.join(out)

html = markdown.markdown(text, extensions=['tables', 'fenced_code', 'footnotes'])
html = re.sub(r'@@M(\d+)@@', lambda m: store[int(m.group(1))].replace('&', '&amp;').replace('<', '&lt;').replace('>', '&gt;'), html)
# Display math standing alone in a paragraph becomes a block.
html = re.sub(r'<p>(\$\$.*?\$\$)</p>', r'<div class="disp">\1</div>', html, flags=re.S)

# The source has one sentence per line. A browser shows a line break between two Japanese sentences as a
# space, so join such lines (outside <pre>): a break after Japanese punctuation that is not followed by a block tag.
BLOCK = r'(?!\s*</?(?:p|li|ul|ol|div|table|thead|tbody|tr|td|th|h\d|pre|hr|blockquote)\b)'
segs = re.split(r'(<pre>.*?</pre>)', html, flags=re.S)
html = ''.join(x if x.startswith('<pre>') else re.sub(r'(?<=[。、：）」])\n' + BLOCK, '', x) for x in segs)

title = re.search(r'<h1>(.*?)</h1>', html).group(1)
page = f'''<!DOCTYPE html>
<html lang="ja"><head><meta charset="utf-8">
<title>{title}</title>
<script>
window.MathJax = {{ tex: {{ inlineMath: [['$','$']], displayMath: [['$$','$$']] }},
  chtml: {{ scale: 1.0 }} }};
</script>
<script async src="https://cdn.jsdelivr.net/npm/mathjax@3/es5/tex-chtml.js"></script>
<style>
body {{ font-family: "Yu Mincho", "Hiragino Mincho ProN", serif; max-width: 46em;
  margin: 3em auto; padding: 0 1.5em; line-height: 1.85; color: #222; font-size: 16px; }}
h1 {{ font-size: 1.6em; text-align: center; margin-bottom: .3em; line-height: 1.4; }}
h1 + p {{ text-align: center; font-size: 1.1em; margin-top: 0; }}
h1 + p + p {{ text-align: center; color: #555; }}
h2 {{ font-family: "Yu Gothic", "Hiragino Sans", sans-serif; font-size: 1.3em;
  border-bottom: 1px solid #999; padding-bottom: .2em; margin-top: 2.2em; }}
h3 {{ font-family: "Yu Gothic", "Hiragino Sans", sans-serif; font-size: 1.1em; margin-top: 1.8em; }}
table {{ border-collapse: collapse; margin: 1.2em auto; font-size: .95em; }}
th, td {{ border-top: 1px solid #bbb; border-bottom: 1px solid #bbb; padding: .35em .9em; }}
thead th {{ border-top: 2px solid #333; border-bottom: 1px solid #333; }}
tbody tr:last-child td {{ border-bottom: 2px solid #333; }}
code {{ font-family: Consolas, monospace; font-size: .9em; background: #f3f3f3; padding: 0 .25em; border-radius: 3px; }}
pre {{ background: #f6f6f6; padding: .8em 1em; overflow-x: auto; font-size: .85em; line-height: 1.5; border-radius: 4px;
  white-space: pre-wrap; overflow-wrap: anywhere; }}
pre code {{ background: none; padding: 0; }}
.disp {{ margin: 1em 0; overflow-x: auto; overflow-y: hidden; }}
p:has(> img) {{ text-align: center; margin-bottom: .2em; }}
img {{ max-width: 100%; vertical-align: top; margin: 0 .6em; }}
/* two or three figures in one paragraph stay side by side, on screen and in print */
p:has(> img:nth-of-type(2)) img {{ max-width: 46%; margin: 0 1%; }}
p:has(> img:nth-of-type(3)) img {{ max-width: 31%; margin: 0 .5%; }}
img {{ break-inside: avoid; }}
table {{ break-inside: avoid; }}
.footnote {{ font-size: .9em; color: #444; }}
</style></head><body>
{html}
</body></html>
'''
open(dst, 'w', encoding='utf-8').write(page)
print('math pieces:', len(store))
