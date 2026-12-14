# The website

The [public site](https://cheesejaguar.github.io/tintype/) introduces
Tintype's nonprofit work, invites funding and offers a free photo checker.
GitHub Pages serves [site/](../site/) directly. No build step is required.

- [Product and audiences](../PRODUCT.md) and [design system](../DESIGN.md)
- [Consent, storage and the flow of a visit](CONTRIBUTIONS.md)
- [Public checker API](API.md#public-demo-mode) and [hosting](HOSTING.md)

## Homepage

The opening pairs **Check a photo** with the official App Store badge.
The main navigation links directly to the [leaderboard](../site/leaderboard.html).
**Support us** stays visible in the masthead even when the navigation folds
into a menu. All paths below are fragments of [index.html](../site/index.html).

| Destination | Purpose |
| --- | --- |
| `#mission` | Explain who needs a free detector and how to inspect the project. |
| `#reading` | Show the top five detectors by F1 on the open benchmark. Link to the full leaderboard, the separate speed comparison and the blind test. |
| `#support` | Seek grants and computing resources to test new generators and shared images and publish results. **Discuss funding** opens an email to `shadow@tzel.ai`. Show the address for people without a mail app. |
| `#try` | Choose or drop a photo, check it and optionally report a mistake. |
| `#contribute` | Explain retention and let visitors withdraw images with this browser’s receipts. |
| `#benchmark` | Summarise the blind test, link to the leaderboard and notes and disclose further results. |
| `#quickstart`, `#install` | Offer the App Store download, iPhone overview, command-line installers, sample commands, credential checks, batch processing and API instructions. |

Use native `details` for the art credit, contribution manager, extended
results and command groups. [site.js](../site/site.js) opens the relevant
group on page load or a fragment change. Keep direct links to `#sample`,
`#provenance`, `#turbo`, `#api` and `#contribute` working.

### Illustration and evidence

The [opening and mission illustrations](WEBSITE-ART.md) are AI-generated. [lens.js](../site/lens.js)
samples only the displayed artwork and draws a stylised mosaic in a canvas.
It neither runs the detector nor reads a visitor's upload.
**AI-generated artwork** explains why seeing pixels alone tells us little
about a picture's origin. Keep that explanation available without scripting.

The [leaderboard tests](../scripts/benchmark/test_leaderboard.py) compare
the homepage ranking and top five scores with the open leaderboard.
Count only detectors with a score.

The [resizing example](../site/benchmark-notes.html#resizing) uses the
landscape with the red door.
[Recorded default CPU scores](PROVENANCE.md#same-image-different-files)
are 0.874 for the original and 0.420 for the resized file. The
[sample commands](LAUNCH.md#release-page-and-demo) compare both files and try the resized copy again in sensitive mode. Sensitive mode gives 0.974 on that copy.
Keep the two comparisons and the iPhone's own measurements distinct.

The [benchmark notes](../site/benchmark-notes.html) document the
preregistered blind test of 23,843 files. The expanded table and checker
error rates refer to photo batch 9, a separate 24,961-photo comparison
which the project had already seen during research. Quote only registered
[benchmark results](PREREGISTRATION.md) and keep their caveats visible.

## Checker and consent

Call it the checker in visitor-facing copy. `--demo` is the server option.
The checker and the separate [reporting service](CONTRIBUTIONS.md) have
independent availability and limits. Keep `site/index.html`, `site/site.js`,
the terms, the privacy notice and both services aligned.

1. **Choose a photo.** The checker accepts one JPEG, PNG or WebP up to
   10 MB and 50 megapixels. Each network shares an allowance of 30 photos
   per 10 minutes and 200 per UTC day. Show the allowance and any wait.
2. **Score the file.** Upload the original with a generic filename.
   The server scores it in memory and discards it. The browser ignores
   earlier blanket choices. Keep the photo in the frame while the panel
   changes. A score above 0.500 is flagged. Show the numeric score,
   threshold, both error rates and limitations of copies.
3. **Report a mistake.** Opening the form requests `GET /v1/misses/config`.
   Offer corrections that differ from the verdict, including partial edits.
   Only AI-generated corrections offer a generator selector. **Send feedback**
   submits a small JSON report. The service retains aggregate counts.
4. **Offer an image only when enabled.** Require the current consent version,
   size limits, a decisive result (below 0.4 or above 0.6), an unedited
   correction label and explicit US adult creator and permissions checks.
   Clear both checkboxes when switching photos or closing the form.
   **Send image and feedback** rechecks availability and uploads a second
   copy under a generic filename. The reporting service strips embedded metadata in memory.
   Do not enable image intake until both Google screening services and
   incident procedures are in place.
5. **Manage contributions.** Save a random ID, date and private removal
   token in local storage before sending an image. If storage fails, keep
   feedback without an image available. Retain the key on uncertain
   delivery. **My contributions** can withdraw images even during an
   intake pause. It can still remove legacy crops. Unreviewed images
   expire after 30 days, approved images within 730 days of submission,
   subject to legal holds. Never publish the images.

## Tintype for iPhone

The iPhone link opens a self-contained set of static pages. The app runs the
photo detector on the phone. Both clients use the same optional reporting
service and retention policy. Keep the links between the two privacy notices
visible. The iPhone pages do not run `site.js`.

| App Store field | Published path |
| --- | --- |
| Marketing URL | [iPhone overview](https://cheesejaguar.github.io/tintype/iphone/) |
| Support URL | [iPhone support](https://cheesejaguar.github.io/tintype/iphone/support.html) |
| Privacy Policy URL | [iPhone privacy](https://cheesejaguar.github.io/tintype/iphone/privacy.html) |

The iPhone release includes these same files. To refresh them from that
checkout, run `python3 scripts/site.py --website /path/to/tintype` there.
Review the resulting diff under `site/iphone/` and check the support address,
the [sitemap](../site/iphone/sitemap.xml) and the app screenshots.

The homepage and iPhone overview link directly to [Tintype on the App Store](https://apps.apple.com/app/id6846359587).
Both pages use the same [local badge](../site/iphone/assets/app-store.svg),
the unmodified [black English SVG from Apple](https://toolbox.marketingtools.apple.com/api/badges/download-on-the-app-store/black/en-us?size=250x83).
The badge remains subject to [Apple's marketing guidelines and artwork licence](https://developer.apple.com/app-store/marketing/guidelines/).
Use it once per page, at least 40 px tall, with a quarter of its height
clear on all sides. Keep the credit in each footer.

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

## Accessibility and device checks

- Test the skip link, keyboard navigation and Escape to dismiss the mobile
  menu. On narrow phones and portrait tablets the browser selects a
  separately composed scene. Check the headline, actions, lens and credit
  in both orientations. Drag the lens, tap the painting, use arrow keys
  and activate the lens button to cycle through details.
- Test the whole check by keyboard. Focus should reach the file input,
  verdict, report button, radio group and conditional image consent.
  Screen readers should
  announce the verdict, score, errors and limits. Keep the gauge
  decorative and include the word “Flagged” in the flagged state.
- Check text contrast, visible focus, 320 px layouts, 200% zoom and
  reduced motion. Without JavaScript, visitors should still find the
  navigation, funding email, research, both sets of install commands and
  a notice pointing from the unavailable checker to installation.
- On iPhone and Android, check touch targets, safe areas, the menu and the
  lens. Try a check on the deployed site, open the generator menu and
  rotate the device. Avoid sticky hover states and automatic field zoom.
  The iOS picker can convert HEIC to JPEG before upload. In that case
  Tintype sees the converted copy.

## Loading and privacy

- [styles.css](../site/styles.css) supplies shared styles and local fonts.
  [home.css](../site/home.css) lays out the homepage. The shared
  [navigation script](../site/navigation.js) handles the menu.
  Keep fonts, images and scripts on the site, with no analytics or cookies.
- Preload the Latin display and body fonts and prioritise the opening
  image selected by `picture`. Load the measured example lazily.
- On load the page requests `/health` to wake the checker and learn its
  version for older builds. This request carries no photo and consumes
  no allowance. Newer builds include `model_version` with each result.
  A scan never waits for health or reporting configuration.

## Trying it locally

```sh
cargo build --release --bin tintype
target/release/tintype serve --device cpu --bind 127.0.0.1:8791 \
  --demo --demo-origin http://localhost:8000
```

In a second terminal, run `python3 scripts/serve-site.py` and open
[localhost:8000](http://localhost:8000). The script points the checker at
the local server and defaults reporting to `http://127.0.0.1:8080/v1/misses`.
Override this with `--misses` for a local service configured to accept the
page’s exact origin. Neither endpoint defaults to production in this script.

For automated coverage, use Node 22 or newer with Playwright and Chromium
installed. The test intercepts all browser requests, serves the site and
bundled demo image locally and simulates both APIs. It checks opt-in,
metadata fields, error recovery, blocked storage, receipt withdrawal and
narrow layouts. Set `TINTYPE_CHROMIUM` to use an existing Chromium binary.

```sh
node scripts/test-site-misses.cjs
```

Add `--host 0.0.0.0` to the site script to preview from a phone on the
same network. The checker above only allows requests from the localhost
page, so checks from the phone will fail.
