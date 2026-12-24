# Contributing

Thanks for helping.

## Principles
- **The check comes before the data, always.** No option or flag may show a result before the lock, or let a page through whose target moved unnoticed.
- **Two answers stay apart.** "Reached" never implies "because of us".
- **"Can't tell" is a result.** Don't soften it, and don't add a score that hides it.
- **No made-up numbers.** What nobody knows stays unknown.
- **Totals, not people.** Personal columns are dropped when the file is read, not later.
- **Works alone.** Links to other skills help when they are installed and are never needed.
- **Standard library only** for scripts. **Small SKILL.md**, detail goes in `references/`.

## Before a pull request
```bash
cd tests && python -m unittest
python tools/emulate.py --launches 100     # after any change to stats.py or measure.py
```
If the answers in the emulation change, update `worked-or-not/evals/RESULTS.md` and the table in the README with a run of 400 launches, also when they get worse.

If you change the Vertigoat example, copy `result.json` to `worked-or-not/assets/example-result.json` too (a test checks they match). If you change the page, render the samples again:
```bash
python worked-or-not/scripts/render.py examples/new-delivery-address-in-track/result.json --brand path/to/vertigoat-brand -o docs/index.html
python worked-or-not/scripts/render.py examples/new-delivery-address-in-track/result.json --default-look -o docs/default-look.html
python worked-or-not/scripts/render.py examples/new-delivery-address-in-track/result.json --look alpine -o docs/alpine-look.html
```

## Test cases
`worked-or-not/evals/` uses the `claude plugin eval` layout. These are real model runs and cost tokens. Their exports come from `python tools/make_test_data.py`.
