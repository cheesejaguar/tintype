#!/usr/bin/env python3
"""Build site/ai-image-detector.html from the checker on the homepage.

The checker's markup, limits and consent copy live in site/index.html. This
script copies them into a page of their own, so the two can't drift apart.
Run it after editing the homepage's #try or #contribute section.

    python3 scripts/build-checker-page.py          # write the page
    python3 scripts/build-checker-page.py --check  # fail if it is stale
"""
import pathlib
import re
import sys

SITE = pathlib.Path(__file__).resolve().parent.parent / 'site'
OUT = SITE / 'ai-image-detector.html'
TITLE = 'Free AI Image Detector: Check if a Photo Is AI-Generated — Tintype'
DESCRIPTION = ('Upload a photo to check it for signs of AI generation. Free, with no account. '
               'Open source, with published error rates. Your photo is discarded after scoring.')
URL = 'https://tintype.ai/ai-image-detector.html'

# Keep every figure here in step with site/benchmark-notes.html.
ANSWERS = '''
    <div class="page-width benchmark-notes" id="about">
      <h2>How accurate is Tintype?</h2>
      <p>In a blind test of 23,843 photos, Tintype v0.6.0 detected 93.05% of the AI-generated ones and wrongly flagged 1.22% of the real ones. We registered the test plan before scoring them. <a href="benchmark-notes.html">Read how we test</a> or <a href="leaderboard.html">compare 20 detectors</a>.</p>

      <h2>When does it get things wrong?</h2>
      <p>It does worse on screenshots and on photos that have been resized or saved again, which includes most pictures shared on social media. Use the original file when you can. <a href="how-to-tell-if-an-image-is-ai.html">Other ways to tell if an image is AI-generated</a></p>

      <h2>What does the score mean?</h2>
      <p>Tintype scores a photo from 0 to 1 and flags scores above 0.5. The score shows how strongly the model sees signs of AI generation. It is not the chance that the photo is AI-generated, and it can’t prove how a photo was made. <a href="benchmark-notes.html#interpretation">How to read a result</a></p>

      <h2>How does it work?</h2>
      <p>A neural network trained on real and AI-generated photos looks for patterns in the pixels. When it is unsure, on about a quarter of photos, it asks a second network for its opinion.</p>

      <h2>What happens to my photo?</h2>
      <p>Our server scores it in memory, then discards it. To keep a photo on your own device, use <a href="iphone/">Tintype for iPhone</a> or the <a href="./#quickstart">command-line tool</a>. Both work offline.</p>

      <h2>Is it really free?</h2>
      <p>Yes, for non-commercial use. There is no account, no paid plan and no advertising. The <a href="https://github.com/cheesejaguar/tintype">source code</a> is public.</p>

      <h2>Can I check photos in bulk or from an AI agent?</h2>
      <p>Yes, by running Tintype yourself. <a href="./#quickstart">Install it</a> to scan folders, serve an HTTP API on your own machine or connect it to an AI assistant with the <a href="https://github.com/cheesejaguar/tintype#agent-skill">agent skill</a> or the <a href="https://github.com/cheesejaguar/tintype#mcp-server">local MCP server</a>.</p>
    </div>
'''


def cut(text, start, end):
    i = text.index(start)
    return text[i:text.index(end, i) + len(end)]


def swap(text, old, new, count=1):
    if text.count(old) != count:
        sys.exit(f'Expected {count} of {old!r} in site/index.html, found {text.count(old)}.')
    return text.replace(old, new)


def build():
    home = (SITE / 'index.html').read_text(encoding='utf-8')
    head = home[:home.index('</head>') + len('</head>')]
    head = re.sub(r'<title>.*?</title>', f'<title>{TITLE}</title>', head)
    head = re.sub(r'(<meta (?:name="description"|property="og:description") content=")[^"]*', rf'\g<1>{DESCRIPTION}', head)
    head = re.sub(r'(<meta property="og:title" content=")[^"]*', rf'\g<1>{TITLE}', head)
    head = re.sub(r'(<link rel="canonical" href=")[^"]*', rf'\g<1>{URL}', head)
    head = re.sub(r'(<meta property="og:url" content=")[^"]*', rf'\g<1>{URL}', head)
    head = re.sub(r'  <script type="application/ld\+json">.*?</script>\n', f'''  <script type="application/ld+json">
    {{
      "@context": "https://schema.org",
      "@type": "WebApplication",
      "name": "Tintype AI Image Detector",
      "url": "{URL}",
      "description": "{DESCRIPTION}",
      "applicationCategory": "UtilitiesApplication",
      "operatingSystem": "Any",
      "browserRequirements": "Requires JavaScript",
      "isAccessibleForFree": true,
      "offers": {{ "@type": "Offer", "price": "0", "priceCurrency": "USD" }}
    }}
  </script>
''', head, flags=re.S)
    # The lens and the opening scene belong to the homepage alone.
    head = re.sub(r'  <link rel="stylesheet" href="home\.css[^\n]*\n', '', head)
    head = re.sub(r'  <script defer src="lens\.js[^\n]*\n', '', head)

    header = cut(home, '  <a class="skip-link"', '</header>\n')
    header = header.replace('href="#main"', 'HREF_MAIN').replace('href="#', 'href="./#').replace('HREF_MAIN', 'href="#main"')

    checker = cut(home, '    <section class="check page-width" id="try"', '    </section>\n')
    checker = swap(checker, '<h2 id="try-heading">Check a photo</h2>', '<h1 id="try-heading">Free AI image detector</h1>')
    checker = swap(checker, 'Upload a photo for a free check. Our server scores it in memory, then discards it.',
                   'Upload a photo to check it for signs of AI generation. No account needed. Our server scores it in memory, then discards it.')
    checker = checker.replace('href="#install"', 'href="./#install"')
    receipts = cut(home, '    <details class="disclosure page-width" id="contribute">', '    </details>\n')

    footer = cut(home, '  <footer class="site-footer page-width">', '</html>\n')
    footer = footer.replace('href="#support"', 'href="./#support"')
    footer = swap(footer, '<a href="ai-image-detector.html">AI image detector</a>', '<a href="#try">Check a photo</a>')

    return (f'{head}\n<body>\n  <!-- Built by scripts/build-checker-page.py from index.html. Edit those instead. -->\n'
            f'{header}\n  <main id="main">\n{checker}{ANSWERS}\n{receipts}  </main>\n\n{footer}')


page = build()
if '--check' in sys.argv[1:]:
    if not OUT.exists() or OUT.read_text(encoding='utf-8') != page:
        sys.exit('site/ai-image-detector.html is out of date. Run python3 scripts/build-checker-page.py.')
    print('site/ai-image-detector.html matches the homepage.')
else:
    OUT.write_text(page, encoding='utf-8')
    print(f'Wrote {OUT.relative_to(SITE.parent)}.')
