# Product

<!-- impeccable:product-schema 1 -->

## Platform

web

## Users

- **Primary: anyone checking an image.** A member of the public who saw a
  picture and wants to know whether it is AI-generated. They arrive at the
  website to check it, usually one picture or a handful at a time.
  (Confirmed by the maintainer, 2026-12-02.)
- **Secondary: developers and researchers** who install Tintype and run it
  on their own machine or server, in bulk or over HTTP.

## Product Purpose

Tintype detects AI-generated photos and video. The website is first a tool:
a visitor checks a photo and gets a score. The website's second job is to
collect training data: with the visitor's consent it keeps a small copy of
the photo, the result, and what the visitor says the picture really is, so
the detector can be improved.

Success for a visitor: an answer about their photo in a few seconds, stated
with its limits. Success for the project: consented, labelled photos from
real use.

## Positioning

An open-source detector whose benchmarks are registered before the data is
read and published with their limitations. It runs on the visitor's own
hardware as one Rust binary, and the hosted checker is the same model.

## Operating Context

- The website is static, served by GitHub Pages from `site/`.
- The checker is `tintype serve --demo` on Cloud Run
  ([docs/HOSTING.md](docs/HOSTING.md)): photos only, one per request, rate
  limits compiled in.
- Contributed photos are stored only when the server is started with a
  contributions directory and the visitor has agreed
  ([docs/CONTRIBUTIONS.md](docs/CONTRIBUTIONS.md)).

## Capabilities and Constraints

- A result is one statistical signal, not proof. The site must say so and
  must not present the tool as anything other than a detector that also
  collects consented data.
- Benchmark figures on the site are quoted from registered reads
  ([docs/PREREGISTRATION.md](docs/PREREGISTRATION.md)); do not add or change
  a figure without one.
- The bundled weights are CC BY-NC-SA 4.0, so the hosted checker stays free
  and non-commercial.
- Budget for the hosted checker: $100 a month (maintainer, 2026-12-02).
- Contributed crops are deleted automatically after 24 months (maintainer,
  2026-12-02).
- No cookies or analytics, and nothing loaded from third parties: the
  three typefaces are served from the site itself.
- Open: the items listed for sign-off in
  [docs/CONTRIBUTIONS.md](docs/CONTRIBUTIONS.md#before-turning-contributions-on).

## Brand Commitments

- The name and wordmark "Tintype".
- The current identity is kept: warm paper, near-black ink, one red accent,
  serif display headlines, mono for measurements (maintainer, 2026-12-02:
  "keep identity, rebuild layout").
- Plain statements with their caveats attached; no claims of certainty.

## Evidence on Hand

- The photo benchmark table and blind-draw results
  ([docs/BENCHMARK.md](docs/BENCHMARK.md), `site/benchmark-notes.html`).
- The AI-generated sample image `site/assets/demo.png` with its recorded
  scores.
- No testimonials, customer names or usage numbers exist; do not invent any.

## Product Principles

1. The tool comes first: a visitor can check a photo before reading anything.
2. Nothing is kept without a clear yes, and a no costs the visitor nothing.
3. Every result carries its error rates.
4. What the page says about data is exactly what the server does.

## Accessibility & Inclusion

Keyboard and screen-reader use of the whole check, consent and feedback
flow; WCAG 2.2 AA contrast; honours reduced motion.
