# Working with other skills

worked-or-not works on its own. When one of these is installed, or the user has its files, use it. When it isn't, say nothing about it unless it would clearly help.

## What comes in
| From | What to do |
|---|---|
| **build-or-not** `.json` | `start.py` reads the targets, the kill criteria (as limits) and the estimate. Confirm each number with the user before locking |
| **fund-or-not** `.json` | `start.py --product <name>` reads what that product had to show |
| **An earlier `result.json`** | Copy it for a second check of the same launch: new `after` period, same targets, lock again |
| **A brand pack** (`<name>-brand`) | `references/brands.md` |
| Analytics, SQL or spreadsheet skills | Let them make the export. The check is agreed first, and the results come from this skill's script |

## What goes out
Offer one, the most useful, after the page is done:
| Situation | Offer |
|---|---|
| The launch came from a build-or-not decision | **build-or-not** to revisit that decision. Today it can't read this file by itself: give it the results as evidence, with their ranges and the strength from `evidence`, and say which targets were reached |
| Planning across products comes next | **fund-or-not**. It will say "read this one yourself" about this file. Add the result as evidence to the right product |
| Fix or Measure first | The next check: draft the new `check` now, while nobody has seen data, with a comparison group from the start |
| A meeting | Slides from the page, with whichever slide skill is there. Run the sharing check again |

**Carry the doubt along.** "Reached, but we can't tell why" must not turn into "it worked" in the next document. Only a result with a group that didn't get the change counts as tested (4) in the other skills. Everything else is data (3) at most.

build-or-not is at https://github.com/damjangataric/build-or-not and fund-or-not at https://github.com/damjangataric/fund-or-not. ship-ai-or-not isn't released yet, so don't link to it.
