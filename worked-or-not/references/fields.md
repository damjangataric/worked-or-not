# Fields in `result.json`

Written by you: everything except `locked`, `changes`, `data`, `result`, `answers`, `series`, `seal` and `file_version`, which belong to the scripts.

## Top
- `kind`: always `worked-or-not`. `title`: short, used in the file name. `question`: "Did ... work?".
- `summary`: two or three sentences: result against target, how much of it came from the change, next step.
- `company`, `level` (Feature, Epic, Product), `date`, `status` (`rough`, `draft`, `final`), `readers` (`team`, `leadership`, `board`, `company`), `lang`, `made_up`.
- `decider`, `prepared_by`: roles, not names, unless the user wants names. `check_again`: a date.
- `names`: `launch` and `comparison`, how the page calls the two groups ("Launch valleys").
- `decision`: `title`, `date`, `file` of the decision this checks.

## `check` (locked)
- `launch`: date. `before` and `after`: first and last day.
- `period_column`, `group_column`: names of columns in the export. `launch_group`, `comparison_group`: lists of labels in the group column. `["*"]` as comparison means all the others.
- `design`, `chosen`: see `comparison.md`. `chosen_why`, `compared_with`: one line each, shown on the page.
- `definition_changes`: `[]`, `"unknown"`, or a list of `what`, `when`, `affects` (`both`, `launch`, `comparison`), and `measures` (ids) when it touches only some.
- `agreed`: more agreed lines for the appendix, as `label` and `text` ("What counts", "Not used as proof").
- `date_order` (`dmy`, `mdy`). `rows_are`: `"events"` when each row is one order or event, so that a day without rows counts as zero.

## `measures` (locked, except the labels `name`, `unit`, `decimals`, `chart_title`, `note` and `evidence`), one to three targets plus limits
- `id`, `name`, `role` (`target` or `limit`). The first target leads the page.
- `promise`: the promise in its original words. `target`: the number, or null. `better`: `lower` or `higher`. `target_set`: `before-launch`, `before-data` or `after-results`.
- `kind` with its columns: `share` (`count`, `of`), `average` (`value`, optional `of`), `total` (`value`, optional `per`). See `data.md`.
- `on`: `level` (default) or `change`. Optional: `where` (`{"event": "checkout"}` keeps only those rows), `file`, `unit` ("min", "€"), `decimals`, `chart_title`, `note` (one sentence under the bar), `evidence`.
- **A limit** names the side that is still fine: "stop if more than 5% go wrong" is `better: "lower"`, `target: 5`.

## The rest
- `causes`: `cause`, `found` (`yes`, `no`, `unknown`), `affects` when yes (one group harder than the other counts as that group), `meaning` in one sentence. `cause_evidence`: ids.
- `reasons`: two or three, as `text` and `evidence`. `flip_facts`: `fact` and `would_change` ("Do more").
- `next`: `call` (`do-more`, `keep`, `fix`, `stop`, `measure-first`), `sub` (a few words), `why_different`, `steps` (`title`, `text`, `who`, `by` as a date), `then` (`if` with a number, `do`; two or three cases that leave no hole), `limits_agreed_by` (who agreed to those limits; without it the page calls them a proposal, and it can't be final).
- `worth`: `unit`, `units`, `unit_value`, `currency`, `said_by`, `who_gains`, `measure`. `scopes`: `name`, `note`, `weeks` of work, and `where` (`launch` or `both`) or `volume_per_year`. Optional: `team_week_cost`, `lead`, `note`, and `view` (`yes`, `no`, `not-yet`) with `view_by` when the decider has an opinion.
- `evidence`: `id` (E1), `claim`, `source`, `strength`, `url`. Strength: 0 assumption, 1 opinion, 2 anecdote, 3 data, 4 tested. Only a result with a `random` or `comparison` design can be 4.
- `gaps`: `text`, `who`, `by`. `assumptions`: `text`, `by`. `open_questions`: see `asking.md`.
