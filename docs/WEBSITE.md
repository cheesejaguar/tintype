# The website

The [public site](https://cheesejaguar.github.io/tintype/) introduces
Tintype's nonprofit work, invites funding and offers a free photo checker.
GitHub Pages serves [site/](../site/) directly. No build step is required.

- [Product and audiences](../PRODUCT.md) and [design system](../DESIGN.md)
- [Consent, storage and the flow of a visit](CONTRIBUTIONS.md)
- [Public checker API](API.md#public-demo-mode) and [hosting](HOSTING.md)

## Homepage

The opening links straight to **Check a photo** and **See rankings**.
**Support us** stays visible in the masthead even when the navigation folds
into a menu. All paths below are fragments of [index.html](../site/index.html).

| Destination | Purpose |
| --- | --- |
| `#mission` | Explain who needs a free detector and how to inspect the project. |
| `#reading` | Show the top five detectors by F1 on the open benchmark. Link to the full leaderboard, the separate speed comparison and the blind test. |
| `#support` | Seek grants and computing resources to test new generators and shared images and publish results. **Discuss funding** opens an email to `shadow@tzel.ai`. Show the address for people without a mail app. |
| `#try` | Choose or drop a photo, check it and optionally contribute a crop and feedback. |
| `#contribute` | Explain retention and let people remove crops they contributed from this browser. |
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

Keep the checker copy in `site/index.html` and `site/site.js` aligned with
the server. `cargo test` checks limits, crop size, retention, consent version
and the generator list. Call it the checker in visitor-facing copy.
`--demo` is the server option.

1. **Choose a photo.** The checker accepts one JPEG, PNG or WebP up to
   10 MB and 50 megapixels. Each network shares an allowance of 30 photos
   per 10 minutes and 200 per UTC day. Report remaining checks and any
   wait time beside the frame.
2. **Ask before keeping a crop.** When the server supports contributions
   and the [consent version](CONTRIBUTIONS.md#consent) matches, ask before
   uploading the first file unless a current choice is saved. Give
   **Yes, keep a crop** and **No, just check it** equal prominence. Both
   choices run the check. With collection disabled, skip the question and
   feedback form.
3. **Score the original upload.** Send the file supplied by the picker
   without resizing it in the browser. The server scores it in memory.
   Keep the photo in the frame while the panel below changes. A score
   above 0.500 is flagged. Show the numeric score and threshold, both
   error rates, the limitations of copies and the retention outcome.
4. **Offer feedback.** If the visitor declined to contribute, explain
   that choosing **Keep a crop and send my answer** will save a crop of
   this photo only. State the size and retention period before they act.
5. **Manage contributions.** Keep **Stop contributing** separate from
   removing earlier crops. The server keeps only the agreed crop (at most
   768 pixels per side), score, day and feedback for training and testing.
   It discards the original file, filename and metadata and deletes
   crops after 24 months. The browser holds the removal keys. Warn when
   storage fails and offer removal from the current result.

## Tintype for iPhone

The iPhone link opens a self-contained set of static pages. The app runs the
photo detector on the phone. The upload, contribution and retention rules above
apply only to the web checker. Keep the links between the
two privacy notices visible. The iPhone pages do not run `site.js`.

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
  consent question, verdict and radio groups. Screen readers should
  announce the verdict, score, errors and limits. Keep the gauge
  decorative and include the word “Flagged” in the flagged state.
- Check text contrast, visible focus, 320 px layouts, 200% zoom and
  reduced motion. Without JavaScript, visitors should still find the
  navigation, funding email, research, both sets of install commands and
  a notice pointing from the unavailable checker to installation.
- On iPhone and Android, check touch targets, safe areas, the menu and the
  lens. Try a check on the deployed site, open the feedback keyboard and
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
- On load the page requests `/health` to wake the checker and learn
  whether it accepts contributions under the current consent text. This
  request carries no photo and consumes no allowance. When uncertain,
  default to checking without collection.

## Trying it locally

```sh
cargo build --release --bin tintype
target/release/tintype serve --device cpu --bind 127.0.0.1:8791 \
  --demo --demo-origin http://localhost:8000 --contributions /tmp/tintype-contributions
```

In a second terminal, run `python3 scripts/serve-site.py` and open
[localhost:8000](http://localhost:8000). The script points the checker at
the local server. Omit `--contributions` from the server command to test
with collection disabled. Add `--host 0.0.0.0` to the site script to preview
from a phone on the same network. The checker above only allows requests
from the localhost page, so checks from the phone will fail.
