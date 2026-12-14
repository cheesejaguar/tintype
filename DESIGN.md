---
name: Tintype
description: A kingfisher in flight introduces an open-source detector, its limits and the case for funding its development.
colors:
  sky: "#ffebc3"
  gold: "#ffdc98"
  accent: "#106662"
  accent-hover: "#0a4a4d"
  flag: "#ffba86"
  focus: "#cb5b15"
  paper: "#fffaf0"
  paper-deep: "#eeeede"
  paper-bright: "#ffffff"
  ink: "#103740"
  ink-lift: "#1e5358"
  secondary: "#455d5e"
  rule: "#c4cabe"
  matte: "#103740"
  matte-lift: "#194951"
  matte-rule: "#81a6a4"
  matte-hair: "#527278"
  light-ink: "#fffaf0"
  light-secondary: "#e2e9df"
  light-hint: "#b7d1cd"
typography:
  display:
    fontFamily: "Instrument Serif, Instrument Serif Fallback, Times New Roman, serif"
    fontSize: "clamp(4.7rem, 8.2vw, 9rem)"
    fontWeight: 400
    lineHeight: 0.96
    letterSpacing: "-0.023em"
  headline:
    fontFamily: "Instrument Serif, Instrument Serif Fallback, Times New Roman, serif"
    fontSize: "clamp(2.9rem, 5.2vw, 5rem)"
    fontWeight: 400
    lineHeight: 0.95
    letterSpacing: "-0.02em"
  title:
    fontFamily: "Instrument Serif, Instrument Serif Fallback, Times New Roman, serif"
    fontSize: "clamp(1.9rem, 3vw, 2.6rem)"
    fontWeight: 400
    lineHeight: 1.06
    letterSpacing: "-0.015em"
  figure:
    fontFamily: "Instrument Serif, Instrument Serif Fallback, Times New Roman, serif"
    fontSize: "clamp(2.4rem, 3.8vw, 3.6rem)"
    fontWeight: 400
    lineHeight: 1
    letterSpacing: "-0.015em"
  subhead:
    fontFamily: "Instrument Sans, Instrument Sans Fallback, -apple-system, BlinkMacSystemFont, Segoe UI, sans-serif"
    fontSize: "1.12rem"
    fontWeight: 700
    lineHeight: 1.25
  lede:
    fontFamily: "Instrument Sans, Instrument Sans Fallback, -apple-system, BlinkMacSystemFont, Segoe UI, sans-serif"
    fontSize: "clamp(1.15rem, 1.7vw, 1.45rem)"
    fontWeight: 400
    lineHeight: 1.36
  body:
    fontFamily: "Instrument Sans, Instrument Sans Fallback, -apple-system, BlinkMacSystemFont, Segoe UI, sans-serif"
    fontSize: "1rem"
    fontWeight: 400
    lineHeight: 1.55
  label:
    fontFamily: "Instrument Sans, Instrument Sans Fallback, -apple-system, BlinkMacSystemFont, Segoe UI, sans-serif"
    fontSize: "0.92rem"
    fontWeight: 650
    lineHeight: 1.2
  mono-data:
    fontFamily: "IBM Plex Mono, SFMono-Regular, Consolas, Liberation Mono, monospace"
    fontSize: "1.12rem"
    fontWeight: 400
    lineHeight: 1.25
    fontFeature: "tnum"
  mono-caption:
    fontFamily: "IBM Plex Mono, SFMono-Regular, Consolas, Liberation Mono, monospace"
    fontSize: "0.83rem"
    fontWeight: 400
    lineHeight: 1.4
  wordmark:
    fontFamily: "Georgia, Times New Roman, serif"
    fontSize: "2.05rem"
    fontWeight: 700
    lineHeight: 1
    letterSpacing: "-0.06em"
  action:
    fontFamily: "Instrument Sans, Instrument Sans Fallback, -apple-system, BlinkMacSystemFont, Segoe UI, sans-serif"
    fontSize: "1.05rem"
    fontWeight: 570
    lineHeight: 1.25
rounded:
  command: "0.35rem"
  control: "0.7rem"
  frame: "0.9rem"
  pill: "2rem"
  action: "3rem"
spacing:
  frame-pad: "0.8rem"
  row: "0.85rem"
  gutter-phone: "1rem"
  gutter-small: "1.25rem"
  gutter-medium: "2rem"
  section: "clamp(3.5rem, 7vw, 7rem)"
components:
  action:
    backgroundColor: "{colors.ink}"
    textColor: "{colors.light-ink}"
    typography: "{typography.action}"
    rounded: "{rounded.action}"
    padding: "0.85rem 1.6rem"
  action-funding:
    backgroundColor: "{colors.gold}"
    textColor: "{colors.ink}"
    typography: "{typography.action}"
    rounded: "{rounded.action}"
    padding: "0.85rem 1.6rem"
  first-place:
    backgroundColor: "{colors.ink}"
    textColor: "{colors.paper}"
    rounded: "0.6rem"
    padding: "0.95rem 0.85rem"
  button-primary:
    backgroundColor: "{colors.ink}"
    textColor: "{colors.paper}"
    typography: "{typography.label}"
    rounded: "{rounded.control}"
    padding: "0.7rem 1.1rem"
  button-primary-hover:
    backgroundColor: "{colors.ink-lift}"
    textColor: "{colors.paper}"
  button-primary-disabled:
    backgroundColor: "{colors.paper-deep}"
    textColor: "{colors.secondary}"
  button-quiet:
    backgroundColor: "transparent"
    textColor: "{colors.ink}"
    rounded: "{rounded.control}"
    padding: "0.7rem 1.1rem"
  button-quiet-hover:
    backgroundColor: "{colors.ink}"
    textColor: "{colors.paper}"
  button-on-frame:
    backgroundColor: "{colors.light-ink}"
    textColor: "{colors.ink}"
    rounded: "{rounded.control}"
    padding: "0.7rem 1.1rem"
  button-on-frame-hover:
    backgroundColor: "{colors.paper-bright}"
    textColor: "{colors.ink}"
  frame:
    backgroundColor: "{colors.matte}"
    textColor: "{colors.light-ink}"
    rounded: "{rounded.frame}"
    padding: "{spacing.frame-pad}"
  drop-title:
    backgroundColor: "{colors.light-ink}"
    textColor: "{colors.ink}"
    rounded: "{rounded.pill}"
    padding: "0.8rem 1.35rem"
  drop-title-hover:
    backgroundColor: "{colors.paper-bright}"
  drop-title-disabled:
    backgroundColor: "{colors.matte-rule}"
    textColor: "{colors.light-ink}"
  chip:
    backgroundColor: "transparent"
    textColor: "{colors.ink}"
    rounded: "{rounded.pill}"
    padding: "0.55rem 0.85rem"
  chip-hover:
    backgroundColor: "{colors.paper-deep}"
  chip-selected:
    backgroundColor: "{colors.ink}"
    textColor: "{colors.paper}"
  chip-selected-active:
    backgroundColor: "{colors.ink-lift}"
    textColor: "{colors.paper}"
  command:
    backgroundColor: "{colors.matte}"
    textColor: "{colors.light-ink}"
    rounded: "{rounded.command}"
    padding: "0.75rem 0.9rem"
  input:
    backgroundColor: "{colors.paper}"
    textColor: "{colors.ink}"
    rounded: "{rounded.control}"
    padding: "0.5rem 0.7rem"
    height: "2.6rem"
  note:
    backgroundColor: "{colors.paper-deep}"
    textColor: "{colors.ink}"
    padding: "0.7rem 0.85rem"
---

# Tintype design system

The opening invites a close look at one AI-generated picture. The mission
illustration shows who can use the detector. The open photo rankings show
what Tintype has achieved before the invitation to fund further work.

[styles.css](site/styles.css) defines shared colours, fonts, controls and
content layouts. [home.css](site/home.css) handles the illustrated opening,
mission, rankings, funding section and disclosures.
[leaderboard.css](site/leaderboard.css) extends the shared styles for
comparison tables. The [iPhone pages](site/iphone/) have their own styles.
See [the website guide](docs/WEBSITE.md) for copy, consent and testing.

## Colour and type

- Set dark teal ink on warm paper. The pale gold sky continues behind
  the masthead. Teal links connect the rankings to the full results.
  Use muted rules for rows and secondary ink for supporting text.
- The funding section reverses to paper text on deep teal, with a gold
  action and gold priority headings. The checker uses the same dark
  ground. Peach marks a flagged result, always accompanied by the verdict
  in words. Reserve orange outlines for keyboard focus.
- Pair the aperture symbol with the mixed-case Tintype wordmark in bold
  Georgia. Use Instrument Serif at regular weight for the large headline,
  section headings, questions and verdicts. Instrument Sans carries prose,
  controls and captions. IBM Plex Mono carries commands, table figures and
  checker readouts. Align the F1 scores with tabular numbers.
- Serve the three web fonts and their licences from [assets/fonts](site/assets/fonts/).
  Preload the Latin serif and sans. Keep metric-adjusted local fallbacks
  and `font-display: swap`. The wordmark uses a system font.

## Composition

### Opening

On wide screens, place the headline and actions on the left in open sky
and the kingfisher on the right. Keep the riverside town visible beneath
them. On portrait tablets and narrow phones, use the separately composed
scene with centred text above the bird. Keep the `picture` source query
in [index.html](site/index.html) aligned with the portrait layout in CSS.
Check both compositions whenever the headline, copy or artwork changes.

The magnifying glass is a stylised illustration. It enlarges a mosaic
sampled from the painting. It never scores the image or locates signs
of AI generation. The visitor moves it by dragging, tapping the scene,
pressing arrow keys or activating the lens to cycle through details.
[lens.js](site/lens.js) stores separate positions for the two compositions.
Keep those positions relative to the image as it resizes. The art credit
explains the effect and links to the scoring method.

Place the official black App Store badge beside **Check a photo**.
The masthead links to the leaderboard and keeps the logo and **Support us**
visible at all widths.
On narrow screens the other links fold into a menu. Keep the skip link
and menu keyboard accessible. The page and credit must stand on their
own when the lens or menu script is unavailable.

### From mission to funding

Pair the mission statement with the illustration of neighbours studying
a print. Follow it with Tintype's open benchmark ranking and a compact
table of the top five detectors by F1 score. Highlight the winning row
in deep teal with a gold circle behind the rank. State which photos the
team had seen and link to the blind test. Stack the table below the
summary on narrow screens.

Use a full-width funding section. Pair the invitation and visible email
address with specific uses for support. On small screens, place the
contact first and the research priorities underneath. Reserve shadows
for physical objects and overlays such as the lens, credit and menu.

### Checker

Keep the checker's introduction and upload limits alongside the dark
frame. On a phone the frame follows the introduction, with the limits
below. The frame holds a single photo through four states.

| State | What changes |
| --- | --- |
| Empty | Four viewfinder corners frame a native file input. Dragging a file highlights the target. |
| Scoring | The preview stays in place while a progress line and “Developing…” indicate work. |
| Result | The picture clears. Show the verdict, score, cutoff, error rates and available actions together. |

Keep feedback beneath the frame. Use labelled radio groups, visible
selection and nearby validation messages. Explain what sending an answer
will keep. Keep removal actions and the browser's image receipts accessible
through the contribution disclosure.

### Research and installation

Centre the research summary and links, then place the full results under
a native disclosure. Keep the data in semantic tables with labelled rows
and columns. Emphasise Tintype's row with teal and weight. Preserve table
labels, numeric alignment and context on phones.

Place a text download link under the iPhone introduction and the
command-line installer alongside it. Group sample, origin,
batch and API workflows under disclosures. Use dark blocks with selectable,
wrapping commands and a separate Copy button. Without scripting, show
both platforms with their own labels. Legal and benchmark notes pages use
a narrower single column, a serif title and sans subheadings.

## Interaction and accessibility

- Use rounded primary links for the main destinations, underlined links
  in prose and labelled buttons for actions. Keep each image opt-in unchecked
  by default and make the upload explicit on the send button. Explain disabled controls nearby.
- Preserve visible keyboard focus and do not rely on hover or colour
  alone. Keep text and commands selectable. Allow browser zoom, respect
  safe areas, use 16px form fields and aim for 44px touch targets.
- Keep movement under the visitor's control. Limit automatic motion to
  the checker waiting line, photo development and gauge response. Honour
  reduced motion with a static progress indicator and immediate states.
