# Which brand style to use

A user can have several brand packs installed: their company, their own business, a client each. Each one is a separate skill named `<something>-brand`. Find them all, then let the user choose.

## Find the packs
Look at the skills this session lists, and at the folder they sit in. This prints the name, version and folder of every pack in it:
```
python scripts/theme.py <folder that holds the installed skills>
```
Use the names it prints ("Vertigoat"), not the folder names. A pack the user switched off may not be there; don't guess at others. If the same brand is there twice, offer the higher version only.

## Find the default
The default is what the user already told Claude, in this order:
1. **This chat:** "use the Vertigoat brand". That settles it: use that brand and don't ask.
2. **The project's instructions,** such as "Client work for Hive: use the Hive brand".
3. **The user's own instructions** (account settings, or `CLAUDE.md`), such as "Use the Vertigoat brand unless I name another" or "Use the Alpine look".

4. **The only brand pack installed,** when nothing above names one. Use it from the first version and say so in one line. If the launch clearly belongs to another company, use the default look and ask.

If 2 and 3 name different brands, the project wins. If the default isn't installed, say so in one line and offer the ones that are. Never call a brand the default because it comes first in the list, or because the launch is from that company.

## After a first rough page
Never hold up the first page with a question about style. If 1 to 4 above settles a brand or the Alpine look, use it. Otherwise use the default look, and ask in the message that shows the page. Make it a clickable choice, on the same card as the offer to go through the open questions:

"This is the default look. Want another one?"
- **Several installed:** one option per brand, up to two · The Alpine look, with your initials · Keep the default look. Name the remaining brands in the question
- **None installed:** My brand: I'll send a brand pack, or colours and a logo · The Alpine look, with your initials · Keep the default look

`render.py` prints a `brand question` line with the packs it found for as long as nobody has chosen. If they also said yes to the open questions, wait: the answers and the look go into one new version. A brand: render with `--brand`. Alpine: with `--look alpine`. The default: with `--default-look` from then on and don't ask again. No answer: go on with the result, and ask as below at Finish.

## The Alpine look
Alpine is the look of the skills' demo pages: night blue, orange and pale blue, in the Archivo font. Offer it to anyone without a brand pack, and as the second choice to those who have one. Only the look is on offer: never put Vertigoat's name or logo on a user's page.
```
python scripts/render.py result.json --look alpine
```
- **Company name.** It stands at the top left, with the initials in a square in place of a logo. Save it as `company` in `result.json`. If you don't know it yet, ask in the same message; if the user skips it, the page has no name and no initials. Never guess one.
- **Initials.** The script picks them: Blue Lantern becomes BL, Paperkite becomes P, IBM stays IBM. If the user wants others: `--initials XY`, or `--initials ""` for the name alone. Pass it on every later render too.
- **They have a logo or colours?** Then use a style given now instead. Don't mix the two.

## Ask once
| Installed | What to do |
|---|---|
| None | Ask **once** whether they have a pack to upload, or want the Alpine look with their initials. The other choices are a style given now and the default look |
| One | Nothing: use it, and say in one line that another look is possible |
| Two or three | One option per brand, plus **Another style** (upload a pack, give colours now, the Alpine look or the default look) |
| Four or more | The default brand and the two that fit the work best, plus **Another style**. Name the remaining brands in the question, so the user can type one |

- With a default, put it first and mark it "(your default)". Without one, list the brands by name, recommend none, and add that they can set one: "Use the <Brand> brand unless I name another" in their Claude instructions. The same works for Alpine: when someone picks it, say once that "Use the Alpine look" there makes it their default.
- One brand per page. Never mix colours, fonts or logos from two packs.
- Keep the choice for every render in this chat. Ask again only if the user wants to change it. When they do ("now in the Hive brand"), render again with the other pack; the result itself stays the same.
