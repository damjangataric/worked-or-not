# Writing the page

The reader wasn't in the conversation. In 30 seconds they should know the three answers and the next step, and be able to check each one.

- **`summary`:** two or three sentences, under 55 words: the result against the target, how much of the change came from the launch, and the next step. If the cause is Possible or Can't tell, the summary says so. Not "the feature reduced failures by 4 points" when a season did part of it.
- **`reasons`:** two or three, strongest first, each with a number and evidence. At least one is the uncomfortable one.
- **`next.steps`:** one or two steps, each with who and by when, then `then`: what happens at which number, the middle case included. "Most of the gain is left" is no limit, "fewer than 5 in 100 cancelled" is. One next step, not a list of ideas.
- **`causes[].meaning`:** what it means for the result, in one sentence. Say what is known. "It should lower their result" is a guess: write "could", and put the guess in `assumptions`.
- **`gaps`:** real questions, each once. The page adds the open causes, missing dates and unagreed limits by itself.
- **Words before statistics.** "Between 8 and 11 in 100", "could be zero", "likely". No p-values, no "significant".
- Copy numbers from what the script printed. Round the same way everywhere.
- The change works or doesn't. The team is never the subject: "the reroute needs a dispatcher", not "the Track team missed".
- "Can't tell" stays "can't tell" in every sentence, also in the title and the chat.
- No em dashes, no "not X but Y", no praise words, one hedge per claim at most. Numbers as digits, with unit and date.
- The user's language and product names. Set `lang` if it isn't English; the page's own labels stay English.
- If the unslop skill is installed, run it over the texts before the final page. Keep every number, name and source.
- **Then run the check, always:** `python scripts/wording.py result.json`, before the final render and after unslop. It lists stock phrases, em dashes, leftovers of the chat and unfilled placeholders, with the field and what to do instead. It changes nothing and doesn't judge the rest of the writing.
  - Rewrite each place yourself, then run it again. Keep every number, name, source and quote, and the strength of the claim: "could" stays "could".
  - The user's own words or the right term for the subject ("robust" in statistics): leave it. Don't twist a good sentence to silence the check.
  - The phrase lists are English. In another language, follow the rules above by hand.

## Status
- `rough`: a first version. The page says not to decide on it yet.
- `draft`: complete enough to discuss. The script asks for two reasons, five causes and a next step.
- `final`: only when the user says so.
