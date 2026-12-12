# The website

The website is a tool first: a visitor checks a photo and gets a score. Its
second job is to collect, with consent, the photos and labels Tintype is
trained on. This document records how the homepage is laid out, what each
part says, and what to keep true when changing it.

- Product facts: [PRODUCT.md](../PRODUCT.md).
- Visual system (colours, type, components): [DESIGN.md](../DESIGN.md).
- Data collection, consent and storage: [CONTRIBUTIONS.md](CONTRIBUTIONS.md),
  which also has the flow diagram of a visit.
- The server behind the checker: [API.md](API.md#public-demo-mode) and
  [HOSTING.md](HOSTING.md).

## Tintype for iPhone

The iPhone link opens a self-contained set of static pages. The app runs the
photo detector on the phone. The online checker's upload, contribution and
retention rules apply only to the web checker. Keep the links between the
two privacy notices visible. The iPhone pages do not run `site.js`.

| App Store field | Published path |
| --- | --- |
| Marketing URL | [iPhone overview](https://cheesejaguar.github.io/tintype/iphone/) |
| Support URL | [iPhone support](https://cheesejaguar.github.io/tintype/iphone/support.html) |
| Privacy Policy URL | [iPhone privacy](https://cheesejaguar.github.io/tintype/iphone/privacy.html) |

The iPhone release includes these same files. To refresh them from that
checkout, run `python3 scripts/site.py --website /path/to/tintype` there.
Review the resulting diff under `site/iphone/` and check the support address,
the [sitemap](../site/iphone/sitemap.xml) and the app screenshots. Use only
the public product URL assigned by Apple for a download link once available.

## Layout

Desktop, first screen. The frame is the hero; the question beside it is the
only headline above the fold. The drop target is marked by four corner marks,
as on a camera's ground glass, not a dashed box.

```text
+----------------------------------------------------------------------------+
| TINTYPE   Check a photo  Reading a result  Benchmark  Leaderboard  iPhone  Install  GitHub |
+----------------------------------------------------------------------------+
| Is this photo                 | +----------------------------------------+ |
| AI-generated?                 | | . . . . . . . . . . . . . . . . . . .  | |
|                               | | .                                    . | |
| Add a photo and Tintype       | | .           [ Choose a photo ]       . | |
| scores it in a few seconds.   | | .            or drop one here        . | |
| Free, no account, and nothing | | .   JPEG, PNG or WebP · up to 10 MB  . | |
| is kept unless you say yes.   | | . . . . . . . . . . . . . . . . . . .  | |
|                               | +----------------------------------------+ |
| Accepts    one photo, 10 MB…  |  how the photo is handled · terms · privacy |
| Allowance  30 per 10 min…     |                                            |
| Result     a signal, not proof|                                            |
+----------------------------------------------------------------------------+
```

The frame, state by state. The photo stays in place; the panel under it
changes.

```text
 asking (once)                 scoring               result
+--------------------------+  +------------------+  +----------------------------+
| Your photo   Check another|  | Your photo       |  | Your photo   Check another |
| [photo, dark and warm]   |  | [photo, dark]    |  | [photo, developed]         |
| Keep a crop of this photo|  | Developing…      |  | Flagged: likely AI-generated|
| to help train Tintype?   |  | ---- hairline -- |  | 0 ------|----------▮---- 1 |
| what is kept, what is not|  +------------------+  | Score 0.912 · above 0.500… |
| [Yes, keep a crop]       |                        | error rates at this setting|
| [No, just check it]      |                        | A crop was kept until … Remove|
+--------------------------+                        +----------------------------+
                                                     What is this picture, really?
                                                     (AI-generated) (A real photo)
                                                     (Real, edited with AI) (I don't know)
                                                     How do you know?  Made with [ ▾ ]
                                                     [Send answer]
                                                     You are contributing … Stop contributing
                                                     29 of 30 photos left …
```

Below the checker, in this order:

1. **A score, not proof** (`#reading`): what a score is, the two error rates
   at the checker's setting, why copies are harder, and the sample image the
   default setting misses.
2. **Help it keep up** (`#contribute`): what is kept, what never is, for how
   long, what for, and the list of crops kept from this browser.
3. **The benchmark** (`#benchmark`) links the table and its caveats to the
   detector leaderboard, speed comparison and detailed notes.
4. **From one file to a whole feed** (`#quickstart`, `#install`): install
   commands and the command-line and API workflows, unchanged.

On a phone the order is: question, one sentence, frame, then the small
print (what it accepts, the allowance). The frame and its button are on the
first screen at 375 by 812.

## Detector leaderboard

The [leaderboard](https://cheesejaguar.github.io/tintype/leaderboard.html)
has a table per photo set, a speed comparison and a model directory.
Link to a cohort with `?split=blind`, or use `?view=speed` and `?view=models`.
The static tables work without JavaScript. The browser adds sorting, a name
filter and a results-only option. CSV includes the filtered rows in display
order and every metric, including those hidden on small screens.

See [Claude’s ML queue guide](benchmark/LEADERBOARD-QUEUE.md) before
scheduling evaluations. Use [leaderboard.json](../site/leaderboard.json)
for public aggregates only. Never upload individual predictions or media.

- Give each detector a stable ID, name, variant, license and HTTPS project
  URL. Include optional checkpoint bytes with the files URL. Record offline
  support only when verified.
- A planned cohort has a sample target and empty `runs`. For each approved
  run add a report URL in `source`, counts of generated (`positive`) and real
  (`negative`) images, and `scores` keyed by detector ID. Supply integer `tp`
  and `fp`, optional `recallAt1` in percent and optional `auroc` from 0 to 1.
  Keep identical files and class counts across runs in a cohort.
- In `speed.runs` use `ms` for the three per-photo times in milliseconds,
  `scored` for actual coverage and optional `peakMB` for comparable peak RAM.
  Add measurements only under the same timing protocol and hardware.
- Omit missing scores. Use null or omit unavailable optional fields.
  The generator displays a literal `-` for unknown values and leaves them
  unranked. A measured zero stays zero. F1 is derived from pooled counts.
  Ranks use displayed F1 or median time, with ties sharing a rank.

Regenerate the marked tables in `site/leaderboard.html` from the repository
root. Commit the JSON, generated page and supporting report together.

```sh
python3 scripts/leaderboard.py
python3 scripts/leaderboard.py --check
python3 scripts/benchmark/test_leaderboard.py
node --check site/leaderboard.js
```

## Copy

All homepage copy lives in `site/index.html` and `site/site.js`. The rules:

- **Say what the server does, exactly.** `cargo test` compares the pages
  with the server's constants: the limits, the crop size, the retention
  period, the consent version and the list of generators. Change the
  constant and the page together.
- **Every result carries its error rates.** The sentence under a score is
  not optional.
- **No new figures.** Benchmark numbers are quoted from registered reads
  ([PREREGISTRATION.md](PREREGISTRATION.md)).
- **Controls name their action.** "Yes, keep a crop", "No, just check it",
  "Keep a crop and send my answer", "Remove it", "Stop contributing".
- **It is "the checker" to visitors**; "demo" is the server mode's name in
  the code and the API reference.

| Block | Where | Text |
|---|---|---|
| Headline | `#headline` | Is this photo AI-generated? |
| Lede | `.lede` | Add a photo and Tintype scores it in a few seconds. Free, no account, and nothing is kept unless you say yes. |
| Primary action | `.drop-title` | Choose a photo · or drop one here |
| Consent question | `#ask-title`, `#consent-text` | Keep a crop of this photo to help train Tintype? followed by the consent text (versioned; see [CONTRIBUTIONS.md](CONTRIBUTIONS.md#consent)) |
| Waiting | `#demo-wait` | Developing… |
| Verdict | `#demo-verdict` | Flagged: likely AI-generated · Not flagged: likely real |
| Kept line | `#demo-kept` | A crop of this photo is kept until *date* to help train Tintype, then deleted. Remove it · This photo was not kept. |
| Feedback | `#feedback` | What is this picture, really? · How do you know? · Made with |
| Late contribution | `#feedback-note` | Shown when the photo was not kept: sending the answer keeps a crop of this one photo, and says how large and for how long |
| Usage | `.check-facts`, `#demo-remaining` | 30 photos per 10 minutes and 200 photos per day from your network; then "n of 30 photos left…" after each check |
| At capacity | `site.js` | The checker is at capacity for today… with the time it starts again and the install link |
| Price | lede | Free, no account |

## Accessibility

- The whole flow works from the keyboard: the file input covers the drop
  target and takes focus; the consent question and the verdict receive
  focus when they appear; the label choices are radio groups, so arrow keys
  move within them.
- A status region announces the verdict and score; errors and limits are
  written to a `role="status"` paragraph.
- The gauge is decorative (`aria-hidden`); the score and threshold are in
  the text beside it.
- Text contrast is at least 4.5:1 on paper and on the dark frame. The
  flagged state is red text with the word "Flagged", never colour alone.
- Motion: the photo developing and the gauge mark travelling are the only
  authored motion, apart from the short pressed state of a control, and all
  of it stops under `prefers-reduced-motion`.
- The page reads and works at 320 px wide, at 200% zoom, and without
  JavaScript shows a notice that the checker is unavailable with the
  install link.

## On a phone

The page should feel like a tool on the phone, not a website in a browser.
Each of these is one declaration, and each has a reason:

| What a phone does | What the site does about it |
|---|---|
| A tapped control keeps its hover style until the next tap | Every `:hover` rule sits inside `@media (hover: hover) and (pointer: fine)` |
| The browser flashes grey over a tapped control | `-webkit-tap-highlight-color: transparent`, and every control has its own `:active` state |
| iOS zooms into a field under 16px and stays zoomed | The tool list and the tool-name field are 16px. Zoom itself is never disabled |
| A tap waits to see if it is a double tap | `touch-action: manipulation` on links, buttons, labels and fields |
| A long press selects a button's label | `user-select: none` on controls only; all text stays selectable |
| `vh` is the height with the browser's bars hidden | The frame's sizes use `svh`, the smallest visible height |
| The notch and home indicator | `viewport-fit=cover`, and the body is padded by the safe-area insets |
| Text grows when the phone is turned | `text-size-adjust: 100%` |
| Small targets | On a coarse pointer, chips, buttons and fields are at least 44px tall and inline actions get a larger touch area |
| "Drop one here" means nothing to a finger | That line is hidden on touch-only devices |

Not done, on purpose: pull-to-refresh stays (this is a document that
scrolls, not an app shell), and the page stays light in dark mode, with one
`theme-color` matching the paper at the top.

None of this can be confirmed in a desktop browser's phone mode. Sticky
hover, the tap flash, the zoom into a field, the tap delay and the safe
areas only show on a real phone: open the deployed page on an iPhone and an
Android phone, check a photo, answer the questions with the keyboard open,
and turn the phone on its side once. On iOS, a HEIC photo is converted to
JPEG by the photo picker before it is sent, so what the detector reads is
the phone's conversion, not the original file.

## Performance

- No frameworks, analytics or third-party requests. The page is one HTML
  file (about 29 kB), one stylesheet (31 kB) and one script (23 kB), before
  compression.
- The three typefaces are served from the site: Instrument Serif,
  Instrument Sans (one variable file for every weight) and IBM Plex Mono in
  two weights, about 65 kB for Latin text, with Latin Extended loaded only
  when a page needs it. The serif and sans are preloaded; text shows at once
  in a fallback sized to the same width, so lines do not move when the font
  arrives.
- The only image, the sample, is below the fold and loads lazily.
- On load the page sends one empty request to the checker's `/health`. It
  wakes a stopped server, so the first photo does not wait for a cold start,
  and tells the page whether to ask about contributing.
- A photo is sent as the original file, never resized in the browser:
  resizing would change what the detector reads.
- A contributed photo's crop is cut on the server while the photo is being
  scored, so contributing adds little to the wait.

## Trying it locally

```sh
cargo build --release --bin tintype
target/release/tintype serve --device cpu --bind 127.0.0.1:8791 \
  --demo --demo-origin http://localhost:8000 --contributions /tmp/tintype-contributions
```

Then `scripts/serve-site.py` serves `site/` on port 8000 with the checker
pointed at that server; open `http://localhost:8000`. Add `--host 0.0.0.0` to
open the page from a phone on the same network (the local checker answers
only a page on localhost, so on the phone the checks themselves will fail). Leave
out `--contributions` to see the page when the server is not collecting: no
question, no feedback form.
