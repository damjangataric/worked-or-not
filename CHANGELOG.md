# Changelog

All notable changes to this project are documented here. The format follows [Keep a Changelog](https://keepachangelog.com/en/1.1.0/), and versions follow [Semantic Versioning](https://semver.org/): patch releases are fixes only.

## [0.3.0] - 2026-12-24

### Changed
- **It uses the writing skill you have.** If you have a skill that edits text so it doesn't sound machine-written, the page's texts go through it first, whatever it is called. It is found by what it does, so a skill with a similar name that restyles screens is left out. Claude says which one it used. Without one, everything works as before.
- **"Promised and delivered" stays with its bars in the PDF.** No box is cut in half between two pages, also with long texts, and a title stays with what follows it.
- **On phones, each name in the chart's legend stays next to its line.**
- The "all numbers are made up" label on an example now stands next to the logo.
- **More white space in the two boxes with the reasons and what would change the call**, at the sides and between the rows.

## [0.2.0] - 2026-12-24

### Added
- **A writing check on every page.** A script looks through the page's texts for wording that reads as machine-written: stock phrases, vague praise, "not only X but Y", em dashes, leftovers of the chat and unfilled placeholders. Claude gets the place and the reason, rewrites it, and keeps your numbers, names, sources and quotes. It works without the unslop skill, which still runs first if you have it. The phrase lists are English; leftovers and placeholders are found in every language.

### Changed
- The background around the page is a step deeper, so the page and its appendix stand out from it. The PDF still prints on white.

## [0.1.0] - 2026-12-24

First version.

- **Three separate answers about one launch:** did it reach the target, did our change cause it, and was it worth it. Then one next step: do more, keep, fix, stop or measure first.
- **The check is agreed and locked before anyone sees the numbers.** The page refuses targets, dates or results that changed afterwards. A correction needs a reason, and the page shows it.
- **Reads exports as they come:** CSV, TSV and Excel, daily, weekly or monthly, with title lines, repeated rows and missing weeks. Columns about single people are dropped.
- **Works out how sure it is:** ranges for shares, averages and effects (a total is a full count and has none), and a comparison with a group that didn't get the change, or with the same weeks last year.
- **What it was worth**, from one number that somebody can vouch for.
- **Starts from a build-or-not or fund-or-not decision**, or from a chat.
- A page and a PDF, in your brand, the Alpine look or the default look. It offers to go through the open questions with you.
- **Tested on made-up launches only**, not on a real one yet. The README says what was tested and how often it was wrong.
