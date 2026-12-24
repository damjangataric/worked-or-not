# What to compare with, and what the answers mean

A number after launch says little by itself. It has to beat what would have happened anyway. In our simulated launches where the change did nothing, before and after alone met the target in about 7 of 10 cases, just because a good season came.

## Choose the best one available
| `design` | What it is | Best possible answer |
|---|---|---|
| `random` | Chance decided who got it (an A/B test, a lottery of shops) | **Yes** |
| `comparison` | A similar group didn't get it, or got it later | **Likely** |
| `last-year` | No group, but the same weeks one year earlier are in the export | **Possible** |
| `before-after` | Only before and after | **Can't tell** |
| `users` | People who use it against people who don't | **Can't tell**, always |

**Finding a comparison group when the user says there isn't one:** a rollout in stages (the later areas), another country or language, a plan or customer size that didn't get it, an app version, a platform where it came later. Ask: "Was there anyone who didn't have it yet in the first weeks?"

A good comparison group had numbers that moved the same way before the launch. The script checks this with enough weeks and warns when the groups already moved apart.

Take three or more comparison areas when you can. With one or two, a single local event can look like an effect.

## How the group was picked
`chosen`: `random`, `volunteered`, `convenience`, `bad-numbers` or `unknown`. A place picked because its numbers were bad usually gets better by itself. The answer is then **Possible** at best. The script also notices when every launch area started clearly worse than all the others.

## Periods
- Same length before and after, 8 weeks each when possible, at least 4. Whole weeks, never single days.
- Leave out a launch week with bugs or free trials only if this is agreed **before** the lock.
- Season-dependent business: always `comparison` or `last-year`.

## Did it reach the target?
| Answer | Means |
|---|---|
| Reached / Missed | Totals: the count is on this side. Shares and averages: the whole likely range is |
| Reached, but close / Missed, but close | The result is on one side, the likely range crosses the target |
| Can't tell | Fewer than 30 cases with a range across the target, over a quarter of the weeks missing, or fewer than three weeks |
| Too early | Under three quarters of the planned weeks are in |
| No target set | Nobody set one, or it was set after the results were known |

**A total is a full count, so it has no range.** 5,066 orders a week happened, whatever the reason. Whether the target was reached is then a fact, and all the doubt belongs to the next question: did our change cause it? Only weeks that are missing from the export leave room, and the page says how much. A share or an average does get a range, because a few customers more or less would have moved it.

Stop limits: **Limit hit**, **Limit not hit**, or **Can't rule it out**. The last one matters: 11 wrong parcels in 298 is 3.7%, but the real rate could be 6%. With a limit of 5% that isn't a pass.

## Did our change cause it?
| Answer | Means |
|---|---|
| Yes | Chance decided who got it, and the difference is clearly not zero |
| Likely | A similar group without it improved clearly less |
| Possible | There is a difference, but something else could explain it |
| Unlikely | The group did worse, or the difference is near zero and even the best case is under half of what was promised |
| Can't tell | No fair comparison, or the difference could be zero |

## What the script can't see
- **Counting that changed in one group without anyone saying so.** It looks exactly like a real effect. Always ask.
- **One good week cut out of the export,** or an export made after trying several. Ask who made it and with which filter.
- **Slow effects,** such as people leaving after a year.
