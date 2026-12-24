# worked-or-not for your team

## What it is
A Claude skill that checks after a launch whether it delivered what was promised, and whether the launch was the reason. It ends in one page. It reads your files and connected tools and never writes to them.

## Get it
1. **Whole organisation (admin):** upload `worked-or-not.skill` as an organisation skill.
2. **Just you:** upload `worked-or-not.skill` in your Claude settings under skills.
3. **Claude Code:** `claude plugin marketplace add damjangataric/worked-or-not`, then `claude plugin install worked-or-not@worked-or-not`.

## Get a better answer
- **Before the launch,** write down one target with a number, and keep one group back for a few weeks. Nothing else helps as much.
- **After the launch,** agree on the check before you open the numbers. If you've already seen them, say so. That's fine, and the page says it.
- **Ask for counts, not percentages:** "1,240 deliveries, 118 failed". One row per week and group, 8 weeks before and after.
- **Say what else happened:** campaigns, prices, new tracking.

## Be careful with it
- Ask for exports without names. The skill drops personal columns, but it's better not to have them.
- It judges launches, never people. Don't use it to compare staff.
- "Can't tell" doesn't mean it failed. It means the data can't answer yet.
- The saved `.json` holds weekly totals and group names. Treat it like the export.
