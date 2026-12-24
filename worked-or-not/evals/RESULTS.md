# Test results

**All data here is made up.** There was no real launch to test on when version 0.1.0 was built.

## 1. The maths, on launches with a known effect

`tools/emulate.py` makes up launches with a true effect, writes an export for each, and sends it through the skill's own scripts. The scripts never see the truth. Each row is 400 launches: 16 weeks, usually two launch areas and four without the change. "Yes or Likely" is how often the skill says the change caused the result.

| Made-up launch | Before and after alone: "it worked" | Yes or Likely | Possible | Can't tell | Unlikely | Range holds the true effect |
|---|---|---|---|---|---|---|
| The change works, and clearly reaches the target | 83% | 87% | 8% | 4% | 0% | 96% |
| The change works, but only half as well as promised | 1% | 20% | 3% | 75% | 2% | 97% |
| The change works, and a bad season hides it | 0% | 78% | 6% | 16% | 0% | 96% |
| The change does nothing, and a good season reaches the target | 71% | 0% | 0% | 76% | 24% | 99% |
| The change does nothing, and nothing else happens | 0% | 1% | 0% | 69% | 30% | 97% |
| The change makes it worse | 0% | 0% | 0% | 2% | 98% | 97% |
| Does nothing, launched in the areas with the worst numbers, and they say so | 0% | 0% | 14% | 82% | 3% | 86% |
| Does nothing, launched in the areas with the worst numbers, and nobody says so | 0% | 4% | 12% | 80% | 4% | 84% |
| Does nothing, and every area drifts its own way | 0% | 4% | 1% | 77% | 18% | 91% |
| Does nothing, good season, no group to compare with | 72% | 0% | 0% | 100% | 0% | - |
| Works, but no group to compare with | 84% | 0% | 0% | 100% | 0% | - |
| Works, but only a handful of cases | 56% | 0% | 0% | 100% | 0% | - |
| Does nothing, only a handful of cases | 28% | 0% | 0% | 100% | 0% | - |
| Works, but three of eight weeks after the launch are missing | 83% | 89% | 7% | 4% | 0% | 96% |
| Does nothing, but counting changed in one group, and they say so | 66% | 0% | 0% | 100% | 0% | 9% |
| Does nothing, but counting changed in one group, and nobody says so | 70% | 86% | 7% | 7% | 0% | 7% |
| Bookings: works, 12% more | 78% | 91% | 1% | 8% | 0% | 98% |
| Bookings: does nothing, high season brings 25% more | 100% | 0% | 0% | 74% | 26% | 98% |
| Bookings: does nothing, and every area drifts its own way | 2% | 2% | 0% | 86% | 12% | 96% |
| Chance decided who got it, and it works | 88% | 90% | 2% | 8% | 0% | 96% |
| Chance decided who got it, and it does nothing | 0% | 2% | 0% | 62% | 36% | 96% |
| Does nothing, good season, compared with last year | 72% | 0% | 2% | 72% | 26% | 95% |

- **Target answers** without "but close": 3,986, of which 6 were wrong.
- **Changes that did nothing or did harm** were called Yes or Likely in 34 of 4,800 launches (1%), leaving out the two cases where somebody kept quiet about something.
- **What it can't catch:** when counting changed in only one group and nobody says so, the result looks exactly like a real effect (86%). The skill has to ask, and the page says so when nobody knows.
- **Where the range is too narrow:** launch areas picked for their bad numbers (84 to 86%) and areas that drift their own way (91%). It should be 95%. That's why the first is never called more than Possible when somebody says so.
- **The price of being careful:** an effect half as big as promised is found in only 20% of the launches. With 16 weeks and these numbers, that is what the data allows.

What this doesn't show: how real exports look, and how well the made-up launches resemble real ones. The numbers behind them (14.5% failures, 155 cases per area and week) are invented.

## 2. Whole conversations

The eight cases in this folder use exports from Paperkite, a made-up shop for printed cards, each with a trap and a known truth (`tools/make_test_data.py`). `tests/test_cases.py` sends the same files through the scripts with a sensible check, and all eight come out right.

**The conversations themselves haven't been run**, neither with nor without the skill. This page will hold that table, including the cases where the skill adds nothing. In the tests of build-or-not and ship-ai-or-not, the model without the skill usually made the same call.
