# Getting the numbers

## What to ask for
One row per week and group, with counts. Give the user the exact column list so they can copy it into a message to whoever has the data:

> One row per **week** and **area**, from **1 March** to **20 June**. Columns: week start, area, **all deliveries**, **failed first tries**. Totals only, no names, emails or IDs.

- **For a share, always ask for both counts** (failed and all), never only the percentage. Without the counts nobody can say how sure the number is.
- Daily or monthly rows work too. Rows per order or event also work: `"of": "rows"` counts them.
- Several files are fine. Each measure finds the file with its columns.
- Excel: first sheet unless `--sheet`. Dates such as 03/04/2027: the script asks which way round; use `--dates dmy` or `mdy`.

## Which kind is it?
| `kind` | For | Columns |
|---|---|---|
| `share` | So many out of so many: conversion, failure rate, activation, retention | `count`, `of` |
| `average` | A size per case: basket value, minutes, tickets per customer | `value`, and `of` when the file has a sum and a count |
| `total` | How much there is: orders, visits, revenue, tickets | `value`; `per` when the target is per month |

`on: "change"` is for targets such as "10% more orders" or "no more than 10 minutes longer".
A total also grows with the number of customers. `unit` is what is counted ("orders"), never "%". When both exist, prefer the share (orders per visit) and keep the total as the second target.

## Where it usually is
| Tool | Export |
|---|---|
| **Google Analytics 4** | Explore > Free form. Rows: week or date, plus the group (region, platform, a custom dimension). Values: users or sessions, and key events. Export as CSV. The lines on top are skipped by the script. Check for sampling and for "(other)" |
| **Mixpanel, Amplitude, PostHog** | An insights or funnel report by week, broken down by the group, exported as CSV. Take unique users for shares |
| **Shopify, WooCommerce, Stripe** | Orders or sales over time by week, by market or product |
| **Salesforce, HubSpot** | A report grouped by close week and segment: number of deals, number won, amount. No contact or owner columns |
| **Zendesk, Intercom, Jira Service Management** | Tickets created per week and per tag or product |
| **A database or BI tool** | Offer to write the SQL with exactly the agreed columns. The user runs it |
| **A sales sheet someone keeps by hand** | Fine. Ask what one row is, and whether the definition changed |

**Connected tools:** if one of these is connected, offer to read the totals from there: read only, after the check is agreed, with the period, groups and columns from the check. Save what you got as a CSV, then lock before you look at it, and name the tool and date as source.

## What the script does by itself
- Drops columns with names, emails, phones, IDs, staff and long texts, and says which. If a needed group column was dropped, ask for a coarser one (region, plan size).
- Reports missing weeks, repeated rows and running totals. Weeks with a missing area are left out of totals.
- Keeps only weekly totals in `result.json`. Weeks with fewer than 10 cases are saved without numbers.

## Few customers (B2B)
Eleven customers can't prove a percentage. Say it early: "With 11 customers the honest answer will probably be can't tell." More useful then: usage per customer per week as an `average`, and what those customers say, as evidence with strength 2.
