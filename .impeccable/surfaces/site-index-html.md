---
version: 1
slug: "site-index-html"
primary_target: "site/index.html"
related_targets: []
---

# Homepage (site/index.html)

Mode: Operate. The visitor arrives with a picture and wants an answer; reading comes after.

Audience and job: anyone who saw a picture and wants to know if it is AI-generated. They check one photo or a handful. Secondary: developers who install Tintype (lower on the page).

Task and states: choose or drop a photo; answer the one-time contribute question; wait; read the verdict with its error rates; say what the picture really is; remove a kept crop. States: empty, drag-over, asking, scoring, flagged, not flagged, error, limit reached, checker unavailable, contributions off.

Content that must stay: the benchmark table and its caveats, the install commands, the workflows, the sample image with its recorded miss. No figure changes.

Constraints: static HTML, CSS and one script; no cookies, analytics or third-party requests; nothing kept without a yes; the page states exactly what the server enforces (tests compare them).

Decided 2026-12-02: the three faces the stylesheet names (Instrument Serif, Instrument Sans, IBM Plex Mono) are served from the site. Touch behaviour follows docs/WEBSITE.md, On a phone.

## Direction contract

THESIS: The page is a darkroom print frame you put a photo into. The tool is the hero; it refuses the marketing hero with a headline, a pitch and a demo three screens down.

OWN-WORLD: Warm paper ground, near-black ink, one iron-red accent. One matte-black frame holds the photo and its verdict, as a contact print holds an image and its caption. Serif display for questions and verdicts, sans for prose, labels and controls, mono for measurements, limits, commands and the caption line of a print. Hairline rules, no cards. Red is for links, the flagged state and Tintype's own row in the benchmark table, never a fill.

STORY: The visitor sees where the photo goes, learns nothing is kept unless they say yes, gets a verdict stated with how often it is wrong, and is asked what the picture really is.

FIRST VIEWPORT: Header rule. Left column: the question "Is this photo AI-generated?" in serif, one sentence, the limits in mono. Right column, larger: the matte frame with the drop target filling it and "Choose a photo" as the primary action. On a phone the question is two lines and the frame follows directly.

FORM: the print frame as the working surface. seed: none (pinned) "move the demo near the top of the page so that it's the first thing you see. Think of it as a tool." The world is pinned by the maintainer's answer "Keep identity, rebuild layout".

FINISH: unreviewed and undocumented is unfinished; this build ends with the finish review, the verdict, DESIGN.md, and every shipping raster carrying its provenance
