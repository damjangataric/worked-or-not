# worked-or-not

[![CI](https://github.com/damjangataric/worked-or-not/actions/workflows/ci.yml/badge.svg)](https://github.com/damjangataric/worked-or-not/actions/workflows/ci.yml)

**A Claude skill that checks after a launch whether it delivered what was promised, using your own data.**

[![The top of a sample page in Vertigoat's night blue and orange: the call "Fix", and three answers: reached but close, likely, not yet](docs/images/result-sample.png)](https://damjangataric.github.io/worked-or-not/)

*A sample for Vertigoat, a made-up company that gets parcels to places vans give up on, in Vertigoat's own brand. [Open the full sample page](https://damjangataric.github.io/worked-or-not/), or [the same page in the default look](https://damjangataric.github.io/worked-or-not/default-look.html), which is what you get without a brand pack.*

Created by [Damjan Gataric](https://github.com/damjangataric). For CPOs, heads of product and product managers who promised something and want to know if it happened.

---

## Why

Most launches are never checked. The ones that are get a chart that goes up, and nobody asks whether it would have gone up anyway.

worked-or-not asks three questions and keeps the answers apart:

| Question | Possible answers |
|---|---|
| **Did it reach the target?** | Reached · Reached, but close · Missed, but close · Missed · Can't tell · Too early · No target set |
| **Did our change cause it?** | Yes · Likely · Possible · Unlikely · Can't tell |
| **Was it worth it?** | A range in money, from one number you can vouch for |

Then it suggests one next step: **do more, keep, fix, stop** or **measure first**.

## What it does
- **Locks the target before the data is opened.** You agree on the target, the dates and the comparison first. Afterwards nothing can move without a reason, and the page shows that reason.
- **Takes the data you have.** Exports from Google Analytics, Mixpanel, a shop system, a CRM, a helpdesk or the sales sheet somebody keeps by hand. CSV or Excel. It tells you exactly which columns to ask for.
- **Compares fairly.** With customers, regions or shops that didn't get the change, or the same weeks last year. If there is nothing fair to compare with, it says "can't tell".
- **Shows how sure it is.** Shares, averages and effects come with a likely range, in plain words. A total, such as orders, is a full count and needs none.
- **Looks for other causes** with you: season, tracking changes, another launch, prices, outages.
- **Uses totals, not people.** Columns with names, emails, IDs or staff are dropped before anything is worked out. Only weekly totals are saved.
- **Ends in a page you can share**, with a PDF, in your brand or the [Alpine look](https://damjangataric.github.io/worked-or-not/alpine-look.html) from the demo with your company's initials.

## Install

**Claude apps:** download `worked-or-not.skill` from the [latest release](https://github.com/damjangataric/worked-or-not/releases/latest) and upload it as a skill in your Claude settings.

**Claude Code:**
```bash
claude plugin marketplace add damjangataric/worked-or-not
claude plugin install worked-or-not@worked-or-not
```
Requirements: Python 3.8+ (Claude's code environment has it). Standard library only.

## Use

- *"We launched the new checkout in three countries in August. Did it work? Here's the decision and the export."*
- *"Which export do I need to check if the reorder button did anything?"*
- *"We said we'd stop if more than 5% go wrong. Are we fine?"*
- *"The beta looks great. Should we roll it out everywhere?"*

You get `<title>-result-v1.html`, a PDF, and a `.json` with the saved state. The number goes up when something changes.

## Tested on made-up launches

There was no real launch to test on yet. So **all test data is made up**: 22 kinds of launches, 400 of each, where the true effect is known and the skill's scripts don't see it. [All results](worked-or-not/evals/RESULTS.md), and [the script](tools/emulate.py) to repeat it.

| Made-up launch | "The number is good, so it worked" | worked-or-not says the change caused it |
|---|---|---|
| The change does nothing, and a good season reaches the target | 71% | 0% |
| Orders: the change does nothing, high season brings 25% more | 100% | 0% |
| The change works, and a bad season hides it | 0% | 78% |
| The change works, and clearly reaches the target | 83% | 87% |
| The change works, but only half as well as promised | 1% | 20% |

**In a chat:** two made-up launches were run as whole conversations by the author, with the first test build. Both answers about the cause were right: "likely" for a change that worked, "can't tell" for a Christmas season. The pages had mistakes that are now fixed, and the fixed version hasn't been run in a chat yet. Six more [test cases](worked-or-not/evals) have only gone through the scripts.

The last row of the table is the price of being careful: it often says "can't tell" when a small effect is real.

## Honest limits
- **Not used on a real launch yet.** Real data is messier than made-up data, and two conversations by one person say little about yours.
- **It can't see what nobody tells it.** If tracking changed in only one group and nobody says so, it called the change the likely cause in 86% of the made-up launches. That's why it always asks.
- **Often the honest answer is "can't tell".** Without a group to compare with, it never says more than "possible".
- **Few customers, few answers.** With eleven business customers, no percentage proves anything.
- **It checks one launch at a time** and doesn't run live A/B tests.
- **The page's labels are in English.** The text can be in any language.

## Works with other skills, needs none

| Skill | Together |
|---|---|
| [build-or-not](https://github.com/damjangataric/build-or-not) | Its decision comes in with the targets and stop limits. The result helps when you revisit the decision |
| [fund-or-not](https://github.com/damjangataric/fund-or-not) | What a product had to show comes in. The result is evidence for the next split |
| [brand-system](https://github.com/damjangataric/brand-system) | Your colours, fonts and logo on the page |

**Optional: a writing skill.** If you have a skill that edits text so it doesn't sound machine-written, the page's texts go through it first, whatever it is called. One example is [unslop](https://github.com/jlwin/unslop_ai) by Jean-Luc Winkler (MIT, English and German).

## Credits
Ranges for shares use Wilson's method, checked against the examples in Newcombe (1998). The comparison is a standard difference-in-differences. Evidence strength after Itamar Gilad's confidence meter.

Page design shared with build-or-not and polished with the floor rules of [Hallmark](https://github.com/Nutlope/hallmark) (MIT). Default fonts: [Piazzolla](https://github.com/huertatipografica/piazzolla) and [IBM Plex Sans](https://github.com/IBM/plex), plus [Archivo](https://github.com/Omnibus-Type/Archivo) by Omnibus-Type in the Alpine look, all under the SIL Open Font License 1.1.

## Licence
MIT. See [LICENSE](LICENSE). If you build on it, a credit is appreciated: see [CITATION.cff](CITATION.cff).
