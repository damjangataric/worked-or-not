# Asking the user: clickable choices first

Choosing is faster than typing. Whenever the skill offers a choice, show it as **clickable options** if this session has a tool for that, and fall back to typed options only when it doesn't.

## Which tool
Check the tools available in this session. Don't name the tool to the user; just ask.
- **Claude apps (web, desktop, mobile):** the interactive-options tool (often named `ask_user_input`). It shows single-choice, multi-choice or ranking questions as tappable options at the bottom of the chat, and the user can still type instead.
- **Claude Code and the Agent SDK:** `AskUserQuestion`. 1-4 questions per call, 2-4 options each, a header of up to 12 characters, `multiSelect` for several picks. An "Other" choice for free text is added automatically.
- **Neither available:** write the options in the message as a short lettered list (A, B, C) with the recommended one first, and say the user can reply with a letter.

## How to ask
- **Keep the step label.** Put the progress in the question or header ("Promise", "Check", "Result"), so the numbered steps still read in order.
- **2-4 options.** Put the recommended option first and mark it "(recommended)", with a few words on why. Each option gets a one-line description of what happens if chosen.
- **Best guess as an option.** When you can guess the answer (the launch date, the group, the decider), offer the guess as the first option and "Someone else" or "Skip" as others.
- **Leave room to type.** Every card lets the user answer in their own words; never force a choice that doesn't fit.
- **Batch small questions.** Up to three related questions on one card (launch date, periods and decider), not one card per turn.
- **Open questions stay open.** "What else changed in May?", "Why did the last week drop?" and other facts are asked as plain questions, not squeezed into options.
- **A value can be typed or skipped.** Offer a field with an example of a good answer in it ("such as 14 euros, according to Finance") and a "Skip" next to it. If the app has no field, put the example in the question. The example shows the form of the answer, never a guess at the value.
- **Never make the choice for the user** by preselecting it in text after the card. Wait for the answer.

## Where the skill offers choices
| Step | Question | Options |
|---|---|---|
| Promise | What do you have already? | The decision file or a document · A ticket or page in <the connected tool> · I'll tell you |
| Promise | When was this target set? | Before the launch · Now, before we look · After we saw results |
| Check | Was there anyone who didn't have it yet? | Your guess (other areas, a later rollout) · Same weeks last year · Nobody |
| Check | How was the launch group picked? | They volunteered · It was easy to start there · Their numbers were bad · By chance · Don't know |
| Check | Did the way it is counted change? | No · Yes (then ask what, when and for whom) · Don't know |
| Check | How much do you know about the results already? | Nothing · Some of it · All of it |
| Check | Is this the check you want, whatever comes out? | Yes, lock it (recommended) · Change something |
| Causes | The five usual causes | One card with several picks: Season · Another launch or campaign · Price change or outage · None that we know |
| Value | What is one <unit> worth, and who can say so? | A plain question, with "Don't know" as an option. Never suggest an amount |
| Result | The next step | The suggested one (recommended) · One other that fits · Something else |
| Result | Are these limits right for the next decision? | Yes, use them (recommended) · Change a number · Someone else decides |
| Result | When do we check again? | Your proposal, a date that leaves at least four weeks of new data · Another date · Don't know yet |
| Review | With the first page: go through what's still open? | Yes, one at a time (recommended) · Ask me later · No (see below) |
| Review | Same card, after a first page in the default look: want another one? | <Brand> · The Alpine look, with your initials · Keep the default look (`brands.md`) |
| Finish | Who reads it | Leadership team (recommended) · The team · Board · Whole company |
| Finish | Sharing check, per item | Keep · Use the rewrite · Remove (several items on one card) |

## Going through the open questions
A page often comes with things nobody knows yet: the open questions (`gaps`), and causes nobody could rule out. Don't leave the user to find them. **Offer to go through them, in the message that shows the page:**

> **Go through what's still open?** 3 open questions.
> - **Yes, one at a time** (recommended): I ask, you tap or type, and then I update the page
> - **Ask me later**: I'll offer again before we finish, or when you come back to this page
> - **No**: they stay on the page as open, and I won't offer again

`render.py` prints an `open questions note` with the numbers and the list when the offer is due. Use the page's own count, so the chat and the page agree. Save the answer in `result.json` as `open_questions`, so it lasts:

| Answer | `open_questions` | What happens |
|---|---|---|
| Yes | `done`, once you have gone through them | Ask as below. Afterwards ask only about questions that are new |
| Ask me later | `later` | Don't bring it up in the next replies. Offer once more before the page is final, and when the user comes back with the saved file |
| No | `no` | Don't offer again for this result. If the user asks for the questions themselves, go through them |

No answer, or an answer about something else, counts as "Ask me later". On the first page this shares a card with "Want another look?". When they pick a look and say yes to the questions, remember the look and render both together after the last answer. When they pick only a look, render it straight away. Ask whether the next step is right after this one is settled, not on the same card.

**After Yes:**
1. **One question per turn**, with progress ("Open question 2 of 5"). Start with the ones that could change an answer or the next step.
2. Say in half a sentence what the answer would change.
3. Make it clickable where the likely answers are clear: your best guess first, another likely answer, **Don't know yet**, **Stop here**. A fact or a number is a plain question. Never offer a made-up figure as an option.
4. Skip what can only be learned by a test, interviews or somebody else, and say so at the end: those are next steps. If that is all of them, don't offer. Offer to look first when a connected tool may hold the answer.
5. An answer is evidence like any other: save it with the user as its source and rate it honestly. "Don't know yet" stays open on the page.
6. After the last one, or at "Stop here", update everything the answers touch (run `measure.py run` again when a cause changed), take the answered ones off the open list and render **once**, in the look they picked. Say in 2-4 lines what changed, whether an answer or the next step changed, and what is still open. After "Stop here" with questions left, save `later`.
7. Then ask whether the next step is right.

**Only one thing open?** Ask it straight away, without the offer.
