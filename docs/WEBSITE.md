# The website

The [public site](https://tintype.ai/) introduces
Tintype's nonprofit work, invites funding and offers a free photo checker.
Cloudflare serves a reviewed copy of [site/](../site/) on tintype.ai. GitHub
Pages publishes a separate copy at the original address. Publishing Pages
alone does not update the Cloudflare copy. For every site or model release,
coordinate both deployments with the iOS project’s link owner. Run its
`scripts/play/stage.mjs` against the shipping site checkout, check the staged
worker with `scripts/game/edge-test.mjs`, deploy the verified static bundle
through the Cloudflare CLI, then verify the homepage, scripts, iPhone
notices and game links at both origins. Keep the old Pages endpoint live.

- [Product and audiences](../PRODUCT.md) and [design system](../DESIGN.md)
- [Consent, storage and the flow of a visit](CONTRIBUTIONS.md)
- [Public checker API](API.md#public-demo-mode) and [hosting](HOSTING.md)

## Public links and hosting

Use [tintype.ai](https://tintype.ai/) for published links, structured data,
social previews, the sitemap and installer commands. The homepage and legal
pages use relative asset paths so the GitHub Pages copy can still run at
`/tintype/`. Keep the four installer files served by the Pages workflow
available at the domain root and check their bytes before publicizing them.

- [Check a photo](https://tintype.ai/check) leads to `/#try`. The checker
  shares this fixed URL, without copying the current page query, image,
  result, source or receipt. A canceled share leaves the clipboard alone.
- [Free AI image detector](https://tintype.ai/ai-image-detector.html) is the
  checker on a page of its own, for people arriving from a search. Build it
  with `python3 scripts/build-checker-page.py` after editing the homepage's
  `#try` or `#contribute` section, and run the script with `--check` before
  a release. Its figures must match the benchmark notes.
- [How to tell if an image is AI-generated](https://tintype.ai/how-to-tell-if-an-image-is-ai.html)
  is a guide for people who don't yet have a tool in mind. Its figures must
  match the benchmark notes and the [provenance record](PROVENANCE.md).
  Recheck the Google and OpenAI steps when either company changes its tool.
- [Beat Tintype](https://tintype.ai/play) opens the daily game.
  `https://tintype.ai/g/{id}` identifies a public round. Keep the legacy
  game host available for invitations from older versions.
- Scanner uploads and feedback go straight to Google Cloud Run. The browser
  selects the endpoints in `data-branded-endpoint` and `data-branded-misses`
  only on the exact `https://tintype.ai` origin. The existing Pages site and
  local preview use `data-endpoint` and `data-misses`. Each service allows the
  matching origin. Verify preflight with synthetic requests for each pair.
  The two `web` revision tags serve only the branded origin. Preserve the
  original untagged targets for Pages and shipped apps. On updates, check
  both revision tags, current images and origins before shifting traffic.
  Never route traffic to “latest” by assumption. Keep image intake disabled
  for the web feedback endpoint.
  Keep the site's runtime, credentials and quota enforcement off the static
  site.
- Browser storage is origin-specific. The
  [GitHub Pages receipt manager](https://cheesejaguar.github.io/tintype/#contribute)
  must open on the original site. Never redirect it to the new domain, export
  keys in the URL or exchange local storage between hosts.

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
are 0.998 for the original and 0.420 for the resized file. The
[sample commands](LAUNCH.md#release-page-and-demo) compare both files and try the resized copy again in sensitive mode. Sensitive mode gives 0.974 on that copy.
Keep the two comparisons and the iPhone's own measurements distinct.

The [benchmark notes](../site/benchmark-notes.html) document the
preregistered blind test of 23,843 files. The checker quotes that test's error
rates. The expanded table refers to photo batch 9, a separate 24,961-photo
comparison which the project had already seen during research. Quote only registered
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
4. **Keep corrections image-free.** Neither public website offers a photo
   attachment for feedback, even if a service advertises that capability.
   The iPhone app has its own consent flow and [policy](../site/iphone/privacy.html).
   Simulate any changes to the browser contribution flow on local fixtures only.
5. **Manage contributions.** Keep legacy keys available until the service
   confirms removal. **My contributions** can still withdraw earlier crops
   while new intake is disabled. Never publish contributions or removal keys.

## Tintype for iPhone

The iPhone link opens a self-contained set of static pages. The app runs the
photo detector on the phone. Each client explains its optional reporting
flow and retention policy. Keep the links between the two privacy notices
visible. The iPhone pages do not run `site.js`.

| App Store field | Published path |
| --- | --- |
| Marketing URL | [iPhone overview](https://tintype.ai/iphone/) |
| Support URL | [iPhone support](https://tintype.ai/iphone/support.html) |
| Privacy Policy URL | [iPhone privacy](https://tintype.ai/iphone/privacy.html) |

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

The [leaderboard](https://tintype.ai/leaderboard.html)
has a table per photo set, a speed comparison and a model directory.
Link to a cohort with `?split=blind`, or use `?view=speed` and `?view=models`.
The static tables work without JavaScript. The browser adds sorting, a name
filter and a results-only option. CSV includes the filtered rows in display
order and every metric, including those hidden on small screens.
`leaderboard.js` uses `blocking="render"`, so the controls are in place at
first paint. Without it the tables jump as the page loads.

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
  `scored` for actual coverage, `device` for the verified execution path and
  `peakMB` for the largest of three comparable main-process footprints in
  decimal MB, if measured. Use a run `label` for the timing report and
  `memorySource` for a separate footprint report. The Speed CSV links each
  row to its own evidence. Preserve the original control and report each
  new block’s matched control separately. Flag a drift above 10% in the
  Speed note. Add measurements only under the same protocol and hardware.
- Omit missing scores. Use null or omit unavailable optional fields.
  The generator displays a literal `-` for unknown values and leaves them
  unranked. A measured zero stays zero. F1 is derived from pooled counts.
  Ranks use displayed F1 or median time, with ties sharing a rank.

The page's `Dataset` structured data describes the published results, not the
photos, which Tintype does not distribute. Update its `version` with the
benchmark's. Keep scores out of it, so they cannot go stale.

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
  a notice that the checker needs JavaScript, with a link to installation.
  Crawlers read that notice too, so never say there that the checker is down.
- On iPhone and Android, check touch targets, safe areas, the menu and the
  lens. Try a check on the deployed site, open the generator menu and
  rotate the device. Avoid sticky hover states and automatic field zoom.
  The iOS picker can convert HEIC to JPEG before upload. In that case
  Tintype sees the converted copy.

## Loading and privacy

- [styles.css](../site/styles.css) supplies shared styles and local fonts.
  [home.css](../site/home.css) lays out the homepage. The shared
  [navigation script](../site/navigation.js) handles the menu.
  Load it with `blocking="render"`, so phones fold the menu before first paint
  and the page doesn't jump.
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
node scripts/test-site-links.cjs
```

The link suite intercepts both public origins. It uses a generated PNG and
synthetic receipts, checks share and copy behavior and confirms each browser
origin uses its own endpoints. It makes no external calls.

Add `--host 0.0.0.0` to the site script to preview from a phone on the
same network. The checker above only allows requests from the localhost
page, so checks from the phone will fail.
