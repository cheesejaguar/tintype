---
name: Tintype
description: A photo checker and detector site set as a contact print — warm paper, near-black ink, one iron red, one matte-black frame.
colors:
  accent: "#aa301c"
  accent-hover: "#8a2515"
  flag: "#ff9f8a"
  focus: "#c14b32"
  paper: "#f6f3eb"
  paper-deep: "#ebe6d9"
  paper-bright: "#ffffff"
  ink: "#181818"
  ink-lift: "#3d3a35"
  secondary: "#57534c"
  rule: "#bcb5a8"
  matte: "#1c1c1c"
  matte-lift: "#262626"
  matte-rule: "#6b675f"
  matte-hair: "#535353"
  light-ink: "#f6f3eb"
  light-secondary: "#d6d1c6"
  light-hint: "#a8a297"
typography:
  display:
    fontFamily: "Instrument Serif, Instrument Serif Fallback, Times New Roman, serif"
    fontSize: "clamp(3.4rem, 6.6vw, 6rem)"
    fontWeight: 400
    lineHeight: 0.95
    letterSpacing: "-0.02em"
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
    fontFamily: "Instrument Sans, Instrument Sans Fallback, -apple-system, BlinkMacSystemFont, Segoe UI, sans-serif"
    fontSize: "1.7rem"
    fontWeight: 700
    lineHeight: 1
    letterSpacing: "0.04em"
rounded:
  none: "0"
  print: "0.21rem"
  command: "0.35rem"
  frame: "0.9rem"
spacing:
  frame-pad: "0.8rem"
  row: "0.85rem"
  gutter-phone: "1rem"
  gutter-small: "1.5rem"
  gutter-medium: "2rem"
  gutter: "3rem"
components:
  button-primary:
    backgroundColor: "{colors.ink}"
    textColor: "{colors.paper}"
    typography: "{typography.label}"
    rounded: "{rounded.none}"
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
    rounded: "{rounded.none}"
    padding: "0.7rem 1.1rem"
  button-quiet-hover:
    backgroundColor: "{colors.ink}"
    textColor: "{colors.paper}"
  button-on-frame:
    backgroundColor: "{colors.light-ink}"
    textColor: "{colors.ink}"
    rounded: "{rounded.none}"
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
    rounded: "{rounded.none}"
    padding: "0.8rem 1.35rem"
  drop-title-hover:
    backgroundColor: "{colors.paper-bright}"
  drop-title-disabled:
    backgroundColor: "{colors.matte-rule}"
    textColor: "{colors.light-ink}"
  chip:
    backgroundColor: "transparent"
    textColor: "{colors.ink}"
    rounded: "{rounded.none}"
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
    rounded: "{rounded.none}"
    padding: "0.5rem 0.7rem"
    height: "2.6rem"
  note:
    backgroundColor: "{colors.paper-deep}"
    textColor: "{colors.ink}"
    padding: "0.7rem 0.85rem"
---

# Design System: Tintype

## Overview

**Creative North Star: "The Contact Print"**

The site is a sheet of warm paper with one matte-black frame on it. The frame is where a photo goes and where its verdict is read, the way a contact print holds an image and its caption line. Everything else on the page is paper: ink text, hairline rules, and tables and lists set straight on the ground with no boxes around them.

The system is small on purpose. There is one accent, an iron red, and it is text-coloured, not a surface. There are three type voices with fixed jobs: serif asks the question and states the verdict, sans carries prose and controls, mono carries anything measured or typed. Nothing has a shadow. Paper-side controls are square; only the matte objects (the frame, a command block, the print inside the frame) have rounded corners.

This document records the site as shipped in `site/styles.css` and `site/index.html` on 2026-12-02, refreshed the same day after the stylesheet's colour literals were moved to tokens, red was removed from the button hover and the headline figures, the three typefaces were self-hosted, and a touch layer was added. The identity predates the homepage rebuild and was kept by the maintainer ("keep identity, rebuild layout"). Tokens are CSS custom properties on `:root`; there is no build step and no dark theme (`color-scheme: light`).

**Key Characteristics:**
- Warm paper ground, near-black ink, one iron-red accent.
- One matte-black frame per working surface; everything else sits on paper.
- Serif for questions, verdicts and headline figures; sans for prose, labels and controls; mono for commands, measurements, limits and the caption line of a print.
- Hairline rules (1px) instead of cards. Ink rules separate sections; warm-grey rules separate rows.
- No shadows, no gradients as decoration, no icons beyond one drawn drop mark.
- Motion only where something develops (the photo, the gauge mark, the waiting line) and where a control is pressed.
- Hover is an extra for mice; every control answers a press on any input.

## Colors

A two-ground palette: ink on warm paper, and warm off-white on matte black, joined by one red that changes tint when it crosses onto the dark ground.

### Primary
- **Iron Red** (`accent`, #aa301c): text links, Tintype's own row in the benchmark table, the selected install tab's underline, the invalid-input border, text selection, and the native `accent-color` and caret. 6.0:1 on paper.
- **Iron Red, Pressed** (`accent-hover`, #8a2515): hover colour for red links and link buttons. Text only.
- **Flag** (`flag`, #ff9f8a): the red as it appears on the matte ground, where Iron Red would be too dark. Used for the flagged verdict text, the gauge mark when flagged, and link hover inside the frame. 8.6:1 on matte.
- **Focus Red** (`focus`, #c14b32): the focus outline only (3px, offset 4px). 4.4:1 on paper, 3.5:1 on matte.

### Neutral
- **Paper** (`paper`, #f6f3eb): the page ground and input background.
- **Paper, Deep** (`paper-deep`, #ebe6d9): the one tonal step on paper. Notes that need to stand apart from prose, chip hover, disabled button fill.
- **Paper, Bright** (`paper-bright`, #ffffff): hover fill of the light controls on matte (the "Choose a photo" block and the frame's buttons) and the text colour of a selection. Never a ground.
- **Ink** (`ink`, #181818): body text, primary buttons, control borders, and the rules that open and close sections.
- **Ink, Lifted** (`ink-lift`, #3d3a35): the hover fill and border of the ink button. 10.2:1 under paper text.
- **Secondary** (`secondary`, #57534c): supporting prose, list labels, footer text, unselected tabs. 6.9:1 on paper.
- **Rule** (`rule`, #bcb5a8): hairlines between rows of a list or table. Decorative contrast only; never the colour of text or of a control's only boundary.
- **Matte** (`matte`, #1c1c1c): the frame, the sample print's mount, command blocks.
- **Matte, Lifted** (`matte-lift`, #262626): the drop target on hover and during drag-over, and the hover of a command's Copy button.
- **Matte Rule** (`matte-rule`, #6b675f): lines on matte that carry meaning — corner marks at rest, the gauge track, the waiting line — and the disabled drop button fill. 3.0:1 on matte.
- **Matte Hair** (`matte-hair`, #535353): dividing hairlines on matte — between the two sample scores, beside the Copy button, above the kept line. Decorative contrast only (2.2:1 on matte).
- **Light Ink** (`light-ink`, #f6f3eb): text on matte; the same value as Paper.
- **Light Secondary** (`light-secondary`, #d6d1c6): supporting prose on matte; the gauge threshold tick.
- **Light Hint** (`light-hint`, #a8a297): mono hints and scale labels on matte; the drop mark. 6.7:1 on matte.

### Named Rules
**The Red Is Ink Rule.** Red is the colour of text or of a 1–3px line. It is never a background, at rest or on hover. Text selection is the only place it fills.

**The Two Reds Rule.** Iron Red on paper, Flag on matte. Do not put `accent` on the matte ground or `flag` on paper.

**The Own Row Rule.** On paper, red text that is not a link marks one thing: Tintype's own row in the benchmark table. Other detectors' rows and the headline figures stay ink.

## Typography

**Display Font:** Instrument Serif 400 (with Instrument Serif Fallback, Times New Roman, serif)
**Body Font:** Instrument Sans, variable 400–700 (with Instrument Sans Fallback, -apple-system, BlinkMacSystemFont, Segoe UI, sans-serif)
**Label/Mono Font:** IBM Plex Mono 400 and 700 (with SFMono-Regular, Consolas, Liberation Mono, monospace)

**Character:** A condensed, low-contrast serif set large and tight against a plain sans, with mono reserved for things that were measured or will be typed.

**Fonts as shipped.** All three faces are served from the site itself (maintainer's decision, 2026-12-02): WOFF2 files in `site/assets/fonts` with their Open Font License texts, in latin and latin-ext subsets, declared with `font-display: swap`. The serif and sans latin files are preloaded in the page head. Nothing is requested from a third party. Two metric-matched fallbacks keep lines from moving when the real font arrives: "Instrument Serif Fallback" is local Times New Roman at `size-adjust: 82.4%`, and "Instrument Sans Fallback" is local Arial at 100.6%. The available weights are the limits of the system: serif 400 only; sans anywhere from 400 to 700; mono 400 and 700 only.

### Hierarchy
- **Display** (400, clamp(3.4rem, 6.6vw, 6rem), 0.95, -0.02em, balanced): the page's one `h1`. On legal and notes pages, clamp(3rem, 6vw, 4.8rem). Under 51rem, clamp(3rem, 13vw, 4.4rem). A phrase that must not break ("AI-generated?") is wrapped in a no-wrap span.
- **Headline** (400, clamp(2.9rem, 5.2vw, 5rem), 0.95, -0.02em): section `h2`s on the homepage.
- **Title** (400, clamp(1.9rem, 3vw, 2.6rem), 1.06, -0.015em): the consent question, "Developing…", the verdict, and the feedback question. The serif size used inside and directly under the frame.
- **Figure** (400, clamp(2.4rem, 3.8vw, 3.6rem), 1, -0.015em, ink): the three headline measurements.
- **Subhead** (sans, 700, 1.12rem, 1.25): `h3`s — workflow names, receipts heading. List terms use sans 650 at 1.05rem.
- **Lede** (400, clamp(1.15rem, 1.7vw, 1.45rem), 1.36, max 30ch): the sentence under the `h1`. Section intros use clamp(1rem, 1.45vw, 1.2rem) at 1.42, max 36ch.
- **Body** (400, 1rem, 1.55): prose and form fields (fields stay at 16px so iOS does not zoom into them). Measures run 56–72ch; legal pages are capped at 44rem. Supporting and fine-print prose runs 0.84–0.95rem at 1.45–1.5.
- **Label** (sans, 650, 0.92rem, 1.2): buttons, form labels, chip legends. Nav links are 550; text links and install tabs are 600.
- **Mono data** (400, 1.12rem, 1.25, tabular figures): benchmark table cells. Tintype's row is 700.
- **Mono caption** (400, 0.83rem, 1.4): the caption line of a print and the frame. Other mono text — hints, limits, dates, scale ends, the score line — runs 0.76–0.85rem.
- **Wordmark** (sans, 700, 1.7rem, +0.04em, uppercase): the header wordmark; 1.05rem in the footer. The only uppercase text on the site.

### Named Rules
**The Three Voices Rule.** Serif states a question, a verdict or a headline figure. Sans carries prose, labels and every control, tabs included. Mono carries what was measured or will be typed: scores, limits, dimensions, dates, commands, and the caption line of a print. If a string fits none of the mono cases, it is sans.

**The Serif Stays Large Rule.** Serif is never set below 1.9rem. On legal and notes pages only the `h1` is serif; their `h2`s switch to sans 650 at 1.3rem.

**The One Weight Serif Rule.** Serif is always 400, never bold or italic; no other serif file ships. Emphasis comes from size; the only red serif is a flagged verdict.

## Layout

The page is one column of full-width sections inside a centred container: `min(100% - 6rem, 90rem)`. The side gutter steps down with the viewport: 3rem, then 2rem at 72rem, 1.5rem at 51rem, 1rem at 33rem.

Sections are two columns: a narrow intro (a serif `h2`, one or two sentences, one text link) and a wider body. The ratio is `.82fr / 1.34fr` for content sections and `.8fr / 1.2fr` for the checker, with a gap of clamp(1.5rem, 4vw, 4.5rem). Section padding is clamp(2.6rem, 5vw, 4.8rem) top and bottom. Each section opens with a 1px ink rule; the header closes with one and the footer opens with one.

On the homepage the checker is the first section. Its intro column (the question, the lede, the facts list) is sticky at 1.5rem from the top while the frame column changes height.

Rows inside a section are separated by 1px `rule` hairlines with 0.6–1rem of padding. Spacing is written in rem directly; there are no spacing custom properties.

Breakpoints, as shipped:
- **72rem:** workflows and the reading section's inner grid drop to one column; the sample print is capped at 34rem.
- **51rem:** every section becomes one column. In the checker the intro's children are reordered so the frame follows the lede and the facts list follows the frame. The drop target's minimum height falls from clamp(19rem, 54svh, 31rem) to clamp(15rem, 44svh, 22rem).
- **33rem:** header and footer stack; nav links drop to 0.86rem with a 0.8rem column gap, and the "Check a photo" link is hidden on the homepage because the checker is next; frame padding falls from 0.8rem to 0.55rem; definition rows stack; the two frame buttons go full width; the three measurements stack with horizontal rules.

Legal and notes pages are a single column capped at 44rem inside the same container, with the same header and footer.

Viewport and touch, as shipped:
- The viewport is `width=device-width, initial-scale=1, viewport-fit=cover, interactive-widget=resizes-content`. The page paints edge to edge and the body is padded by the four safe-area insets; the skip link is offset by them too. Zoom is never disabled.
- Heights that depend on the screen (the drop target, the photo's maximum height) use `svh`, with a `vh` declaration before it as a fallback.
- `text-size-adjust: 100%` on the root, so type does not inflate in landscape.
- The page is a scrolling document; overscroll behaviour is left to the browser.

### Named Rules
**The Hover Is Extra Rule.** Every `:hover` rule lives in one `@media (hover: hover) and (pointer: fine)` block at the end of the stylesheet. Nothing a visitor needs is shown only on hover, and no hover style can stick after a tap.

**The Pressed State Rule.** Every control has an `:active` state outside that block. Buttons, chips and the "Choose a photo" block take their hover colours and scale to 0.97 over 0.12s; links, link buttons, tabs and the Copy button change colour only. The scale is removed under reduced motion.

**The 44 Pixel Rule.** Under `(pointer: coarse)`, buttons and fields are at least 2.75rem (44px) tall, chips get 0.8rem of vertical padding, nav links get 0.6rem, and inline actions (link buttons, text links, "Check another photo", the install source links) get an invisible `::after` touch area extending 0.7rem above and below and 0.35rem to each side.

**The Tap Is A Click Rule.** Links, buttons, labels and fields set `touch-action: manipulation`; the root sets `-webkit-tap-highlight-color: transparent` because each control shows its own pressed state. `user-select: none` is applied to controls only (buttons, the drop target, chip labels); prose, figures and commands stay selectable.

## Elevation & Depth

Flat. There are no shadows anywhere in the stylesheet. Depth is two grounds, not layers: paper, and matte objects placed on it. Within paper the only tonal step is Paper, Deep, used for a note or a hover. Within matte the only step is Matte, Lifted, used for the drop target's hover and drag-over.

### Named Rules
**The No Shadow Rule.** Nothing casts a shadow, at rest or on hover. State is shown by a change of fill or line colour.

**The One Frame Rule.** A matte object holds a photo or a command. Prose, lists, tables and forms sit on paper with hairlines, never in a matte or bordered box.

## Shapes

Two corner behaviours, split by ground. Matte objects are rounded: the frame and the sample print's mount at 0.9rem, a command block at 0.35rem, the image inside a frame at 0.21rem. Everything on paper is square (0): buttons, chips, inputs, notes, and also the "Choose a photo" block inside the frame, which reads as a paper-coloured control.

Lines are 1px throughout, with three exceptions: the corner marks (1.5px), the selected tab underline (2px), and the gauge mark and focus outline (3px). Controls on paper have a 1px ink border. Rows have a 1px `rule` border on one side only. No element has a coloured side stripe.

The corner marks are the one recurring figure: four L-shaped marks, arms 1.35rem long and 1.5px thick, at the corners of the drop target. Each is an empty 1.35rem square with borders on its two outer sides, in `matte-rule`, brightening to `light-ink` over 0.25s on hover and drag-over.

## Components

### Frame
The working surface: a matte block (`matte`, 0.9rem radius, 0.8rem padding) that holds one photo and what is said about it. It has four states, set as `data-state` on the frame:
- **empty:** the drop target fills the frame.
- **asking:** caption line, the photo (still dark), the consent question as a serif title, one paragraph in `light-secondary` at 0.9rem, two buttons, and a smaller line (0.8rem) with the privacy link.
- **scoring:** caption line, the photo, "Developing…" as a serif title, and the waiting line.
- **result:** caption line with "Check another photo", the photo at full colour, the verdict, the gauge, the score line, the error-rate sentence, and the kept line above a `matte-hair` hairline.

The caption line is mono 0.83rem, label at left and action at right, never wrapping. The photo is contained to min(38svh, 22rem) with a 0.21rem radius. Links inside the frame are `light-ink`, hovering to `flag`. The same mount without states (`contact-print`) holds the static sample image with a mono caption, two recorded scores divided by `matte-hair` hairlines, and a mono link.

**Motion:** the photo enters at `sepia(.85) brightness(.32) contrast(1.15)` and clears over 1.6s with the ease-out curve when the result arrives. With reduced motion it appears as itself.

### Drop target with corner marks
A label covering the empty frame, with an invisible file input stretched over it. Centred stack: the drop mark (a 48px outlined rectangle with an up arrow, 1.5px stroke, `light-hint`), the "Choose a photo" block (`light-ink` fill, ink text, sans 650 1.02rem, square), "or drop one here" in `light-secondary`, and the limits in mono 0.78rem `light-hint`.
- **Hover / drag-over / pressed:** background to `matte-lift` over 0.25s, corner marks to `light-ink`, the block to `paper-bright`. When pressed the block also scales to 0.97. Hover applies with a mouse only.
- **Touch:** on a device with no hover and a coarse pointer, "or drop one here" is hidden, since a file cannot be dropped there.
- **Focus:** 3px `focus` outline on the whole target, offset 4px, shown for keyboard focus only, as on every other control.
- **Disabled** (checker unavailable or limit reached): `not-allowed` cursor; the block turns `matte-rule` with `light-ink` text. The reason is stated in the status line under the frame, not in the frame.

### Verdict and gauge
The verdict is a serif title in `light-ink`. When the photo is flagged it is `flag`; that is the only colour change. Under it:
- **Gauge:** a 1px `matte-rule` track; a `light-secondary` threshold tick (1px by 0.75rem) at 50%; a mark (3px by 1.25rem, `light-ink`, or `flag` when flagged) positioned by the score. Mono 0.76rem scale ends in `light-hint`: "0", "0.5 · flagged above", "1". The mark travels from 0 to the score over 1.4s with the ease-out curve; with reduced motion it is placed directly. The gauge is hidden from assistive technology; the score line carries the number.
- **Score line:** mono 0.82rem, tabular figures, `light-ink`.
- **Explanation:** sans 0.84rem, `light-secondary`, max 68ch. Always states the false-flag and miss rates.
- **Kept line:** same style, above a 1px `matte-hair` hairline, with a "Remove it" link button when a crop was kept.
- **Waiting line:** a 1px `matte-rule` line with a `light-ink` highlight 35% wide sweeping left to right every 1.5s, linear. Static with reduced motion.

### Buttons
Square, sans 650 at 0.92rem, 0.7rem by 1.1rem padding, 1px border. Colour transitions run 0.15s and the press transform 0.12s. Hover and pressed share colours; pressed also scales to 0.97. Disabled buttons have no hover or pressed state. At least 2.75rem tall under a coarse pointer.
- **Primary (on paper):** ink fill, paper text, ink border. Hover and pressed: fill and border `ink-lift`. Disabled: `paper-deep` fill, `rule` border, `secondary` text, `not-allowed` cursor.
- **Quiet:** transparent, ink text, ink border. Hover and pressed: ink fill, paper text. Used for a destructive-but-reversible secondary action ("Remove all").
- **On the frame:** `light-ink` fill and border, ink text. Hover and pressed: `paper-bright`. The two consent buttons are both this style at equal weight, so that neither answer is favoured.
- **Copy** (inside a command): see Commands.

### Link buttons and text links
- **Text link:** Iron Red, sans 600, underlined (offset 0.2em, thickness 0.06em), hover and pressed `accent-hover`. A section intro ends with one, set as its own line.
- **Inline links** in prose inherit the text colour and underline, and hover to Iron Red; inside lists, notices and notes they are Iron Red at rest.
- **Link button:** a `button` that looks like a text link — Iron Red, 600, underlined, no padding. Used for small actions inside a sentence ("Remove it", "Ask me again"). Hover and pressed: `accent-hover`. Disabled: `secondary`, `progress` cursor. On the frame: `light-ink`, hover and pressed `flag`.
- **Nav links:** sans 550, no underline, ink; hover Iron Red.

### Chips
Radio choices drawn as square outlined labels: 1px ink border, sans 550 at 0.92rem, 0.55rem by 0.85rem padding, laid out inline with 0.4rem between and wrapping.
- **Hover / pressed:** `paper-deep` fill; pressed also scales to 0.97.
- **Selected:** ink fill, paper text. Pressed while selected: `ink-lift`.
- **Focus:** 3px `focus` outline, offset 3px, on the label of the focused radio.
Groups carry a legend in sans 650 0.92rem (or a visually hidden one when the heading above already asks the question).

### Inputs
Select and text input: 1px ink border, square, paper fill, 1rem sans (16px, so iOS does not zoom into the field), minimum height 2.6rem (2.75rem under a coarse pointer), capped at 20rem wide, label above in sans 650 0.92rem. Invalid after input: border Iron Red, with a 0.8rem `secondary` hint under the field stating the accepted characters.

### Notes and status lines
- **Note:** a `paper-deep` block, no border, 0.7rem by 0.85rem padding, 0.86–0.92rem. Used when the visitor needs to know something before acting (what sending an answer will keep; that collection is off).
- **Status line:** sans 550, 0.86–0.88rem, ink, placed beside or under the control it reports on. Empty status lines take no space.
- **Notice:** `secondary`, 0.86rem, max 72ch; the standing data and terms statement under the checker.
- **Allowance line:** mono 0.78rem.

### Hairline lists
Definition lists set on paper, one `rule` hairline between rows, no boxes.
- **Facts list:** two columns, a 6.2rem term in `secondary` 650 0.86rem and a 0.92rem description; hairline above every row and below the last. Stacks at 33rem.
- **Points list:** term in sans 650 1.05rem above a 0.95rem description (max 56ch); hairline between rows, none above the first.
- **Kept list:** the same type with term and description side by side (term column at least 9rem). Stacks at 33rem.
- **Receipts list:** rows with text at left and a mono 0.8rem date and a "Remove" link button at right; hairline above the first row and below each.
- **Measurements:** three columns divided by vertical hairlines, closed above and below; each a serif ink figure over a description of at most 28ch.

### Commands
A matte block (0.35rem radius, minimum height 3rem) holding mono text at clamp(0.78rem, 1.06vw, 0.93rem), wrapping anywhere, selectable in one click. A "Copy" button (sans 650 0.85rem, 5.1rem wide) sits at the right behind a 1px `matte-hair` divider; it is hidden until script runs and reads "Copy" again after confirming. Hover and pressed: `matte-lift`. A sans 0.84rem `secondary` label sits above each command, and the row of source links under the install block is sans 0.88rem.

**Install tabs:** two sans 600 0.88rem text tabs. Unselected `secondary`, hover and pressed ink; selected ink with a 2px Iron Red underline. Without script both panels show, each under its own label.

**Workflow row:** a sans `h3` and one or two 0.9rem sentences at left, the command at right, hairline between rows. One column under 72rem.

### Benchmark table
Set on paper, full width, left-aligned. Header row 0.85rem sans closed by an ink rule; body rows closed by `rule` hairlines; cells 0.58rem by 0.8rem with no outer padding. Row names are sans 1rem; figures are mono 1.12rem with tabular figures. Tintype's row is Iron Red, with its figures at 700. At 33rem the type steps down to 0.75–0.82rem.

### Navigation
Header: wordmark at left, text links at right, minimum height 4.5rem, 1px ink rule beneath. Footer: small wordmark, one line of licence text, text links; `secondary` at 0.85rem, 1px ink rule above. Both stack at 33rem. A skip link appears at top left on focus.

### Legal and notes pages
One column capped at 44rem. Serif `h1`; a mono 0.85rem `secondary` "updated" line; sans 650 1.3rem `h2`s with 2.4rem above; paragraphs and lists 0.7rem apart. Tables follow the benchmark table's rules at 0.92rem with top-aligned cells. The notes page opens with a text link back to the homepage.

## Do's and Don'ts

### Do:
- **Do** put the photo, its caption and its verdict in one matte frame, and keep everything else on paper.
- **Do** separate rows with a 1px `rule` hairline and sections with a 1px ink rule.
- **Do** set every score, limit, dimension, date and command in mono, with tabular figures where numbers align.
- **Do** use Flag (#ff9f8a) for red on the matte ground and Iron Red (#aa301c) for red on paper.
- **Do** show state by changing a fill or a line colour over 0.15–0.25s with `cubic-bezier(.16, 1, .3, 1)`, and switch every transition, the press scale and the waiting animation off under `prefers-reduced-motion`.
- **Do** put every new `:hover` rule in the `(hover: hover) and (pointer: fine)` block and give the same control an `:active` state outside it.
- **Do** make every control at least 44px tall under a coarse pointer, and keep form fields at 16px.
- **Do** keep paper-side controls square with a 1px ink border, and give every focusable control the 3px Focus Red outline.
- **Do** give two answers equal visual weight when the choice is the visitor's to make, as the consent buttons do.
- **Do** state a disabled control's reason in a status line next to it.
- **Do** stay within the weights that ship: serif 400, sans 400–700, mono 400 and 700.

### Don't:
- **Don't** use red as a background, at rest or on hover, as a border around a block, or as a side stripe.
- **Don't** add a shadow, a card, or a second matte object that holds prose.
- **Don't** set serif below 1.9rem, in bold, or in italic.
- **Don't** set prose, tabs or control labels in mono, or scores and commands in sans.
- **Don't** colour another detector's figures or a headline figure red, or use red for emphasis in prose.
- **Don't** use `rule` (#bcb5a8) or `matte-hair` (#535353) as a text colour or as a control's only boundary; they are 1.8:1 and 2.2:1 on their grounds.
- **Don't** write a colour literal in the stylesheet; every colour in use is a custom property on `:root`.
- **Don't** round a paper-side control or square off a matte object.
- **Don't** load a font, script or image from a third party; the three faces are served from `site/assets/fonts`.
- **Don't** disable zoom, show anything on hover alone, or apply `user-select: none` to prose.

### Known drift
Recorded as observed, not as rules:
- Small text sizes are not a scale: mono runs 0.76, 0.78, 0.8, 0.82, 0.83 and 0.85rem; small sans runs 0.84, 0.85, 0.86, 0.88, 0.9, 0.92 and 0.95rem.
- Spacing is written as literal rem values; the `spacing` entries above are the reused values, not custom properties in the stylesheet.
