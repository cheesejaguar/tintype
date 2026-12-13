# Product

<!-- impeccable:product-schema 1 -->

## Platform

web

## Users

- **People checking photos** want a free way to investigate a picture they
  received, a clear explanation of their result and control over their file.
- **Grantmakers and research partners** need to see the problem, what
  Tintype already does, where it fails and how their support could help.
- **Developers and researchers** want reproducible results, code and tools
  they can run locally, in bulk or over HTTP.

## Product Purpose

Tintype is a nonprofit project building free, open-source tools to detect
AI-generated photos and video. The website lets people check a photo,
inspect the evidence behind the detector and contact the project about
funding. Visitors can also report detection errors. During the US image
pilot, adult creators may opt in to contribute one image with a correction.

## Positioning

Show what people can do with Tintype, from checking a photo offline to
scanning an archive. Lead with Tintype's F1 ranking on its open photo
benchmark. Explain the separate blind test and speed measurement, and
link to the methods and reproducible examples in the benchmark notes.
Show how grants and computing time could accelerate testing and releases.

The funding invitation opens an email to [shadow@tzel.ai](mailto:shadow@tzel.ai).
Keep it separate from photo contributions. The site takes no payments and
makes no claims about charity registration or tax treatment.

## Operating Context

- GitHub Pages serves the static [site](site/). The hosted checker runs
  `tintype serve --demo` on [Cloud Run](docs/HOSTING.md) and accepts one
  photo per request. The server enforces file and rate limits.
- The [Rust binary](docs/DISTRIBUTION.md) checks photos and video on the
  user's hardware. The hosted checker uses the same photo detector.
  [Tintype for iPhone](site/iphone/) checks saved photos on the phone.
- The checker discards every uploaded photo. Its optional legacy store
  supports only removal and expiry. The separate [reporting service](docs/CONTRIBUTIONS.md)
  counts corrections without photos. Each image requires explicit consent,
  two successful Google safety checks and private review before dataset use.

## Capabilities and Constraints

- A score measures signs of AI generation. It cannot prove origin or
  establish what happened in a scene. Encourage independent corroboration.
- Only quote benchmark figures from [registered reads](docs/PREREGISTRATION.md).
  Identify the sample, settings and limitations. Keep blind tests distinct
  from development comparisons.
- The code is available under MIT or Apache-2.0. The bundled Tintype
  weights are CC BY-NC-SA 4.0. Keep the hosted checker free and
  non-commercial. Its operating budget is $100 a month (maintainer,
  2026-12-02).
- Pending images expire after 30 days. Approved images expire within 730
  days of submission, subject to legal holds. Visitors can withdraw earlier
  from the browser that holds their keys.
- Serve all fonts, images and scripts locally. No cookies or analytics.

## Brand Commitments

Use the Tintype wordmark and aperture. The illustrated kingfisher and
movable lens invite a closer look. Label the artwork as AI-generated and
keep the visual effect distinct from measured results. See [DESIGN.md](DESIGN.md).

## Evidence on Hand

- [Original and resized files with recorded CPU scores](docs/PROVENANCE.md#same-image-different-files)
  and the [downloadable example](site/assets/demo.png).
- [Photo and video benchmark](docs/BENCHMARK.md), [test notes](site/benchmark-notes.html)
  and [detector leaderboard](site/leaderboard.html).
- [How Tintype evaluates new generators](docs/NEW_GENERATOR_PLAYBOOK.md).
- No documented testimonials, usage counts, named backers or fundraising
  totals. Use measured results and concrete research needs instead.

## Product Principles

1. Offer direct paths to checking a photo and discussing funding.
2. Show both error rates with every checker result and explain how to
   interpret the score in the benchmark notes.
3. Give people the same check whether they agree to contribute or decline.
4. Match the privacy, consent and deletion copy to the server's behaviour.

## Accessibility & Inclusion

Support the keyboard and screen readers throughout navigation, the lens,
the checker, consent and feedback. Aim for WCAG 2.2 AA contrast, preserve
zoom and honour reduced motion.
