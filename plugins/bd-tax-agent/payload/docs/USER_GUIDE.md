# Bangladesh Tax Agent – one-page user guide

**What it is.** A Claude Code agent with a verified knowledge base of Bangladesh tax law and tested calculators. It answers tax questions, works out tax, compares planning options and drafts client reports. It is a preparation tool: every answer and report is a **draft for review by a qualified professional**.

**What it covers.** Income tax (individuals, companies, firms; salary, house property, business, agriculture, capital gains, rebates, surcharges, turnover tax, advance tax, filing windows), withholding (resident and non-resident, FY 2025-26 and 2026-27 tables), tax treaties (17 with confirmed rates), VAT (registration and turnover tax, rates, exemptions, VDS, imported services), supplementary duty, customs duty stack and baggage, excise (bank accounts, air tickets), travel tax, gift tax, stamp duty, land development tax, property-transfer taxes, Bangladesh Bank rules on foreign investment and repatriation. Years: assessment years 2025-26 to 2030-31.

## Getting started
1. Open the `bd_tax_agent` folder in Claude Code. The rules load automatically (`CLAUDE.md` -> `AGENT.md`).
2. Get the latest version first: say **"Update the agent from GitHub"** (or run `git pull`). See `UPDATING.md`.

## Asking a question
Give the taxpayer type, the **income year or assessment year**, and the facts with amounts. For example:
- "Salaried individual, AY 2026-27: basic 36 lakh, allowances 12 lakh, bonus 6 lakh, company car 1,800 cc, listed-share gain 70 lakh, investments 5 lakh. Tax and how to reduce it?"
- "Our company pays a Japanese parent a dividend of Tk 2 crore. Withholding rate and documents?"
- "Trader with Tk 40 lakh turnover: VAT or turnover tax?"
- "Cost of registering a gift of a Gulshan flat to my brother?"
- "Register a private company with Tk 1 crore authorised capital – documents, fees and first-year filings?" / "Steps and tax to sell 40% of our private company's shares?"

Year rule: the **income year** runs 1 July to 30 June; the **assessment (tax) year** is the year after. AY 2026-27 = income year 2025-26.

**Answers** come as: conclusion -> law (Act/SRO section) -> NBR position -> practical steps, with a figures table, assumptions and open points.

## What the tags mean
| Tag | Meaning | How to treat it |
|---|---|---|
| `[V]` | Checked against the law itself (gazette, Act, SRO, NBR/Bangladesh Bank document) | Reliable as of the date in the source |
| `[S]` | Big 4 commentary or other secondary source (named) | Good guidance, not law |
| `[S-press]` | Reported by a named news outlet | Confirm before relying on it |
| `[verify]` | Unconfirmed, proposed, or a judgement call | Check before giving advice |

Open questions are listed in `reference/conflicts_to_confirm.md`; the agent shows both positions when they matter.

## Client reports
- Say **"Make a client report"** (or name the format). You get Word, PDF, Excel and PowerPoint in `output/`, each with headline figures, a key-message box, tables, a chart and a "draft for review" notice.
- **Company annual tax position:** copy `templates/company_intake_example.json` into `input/`, fill it in (add `income_year_end` and `filing_date` to apply the filing-window rebate or charge), and ask for "the company's annual tax position and report". Every figure in the recommendations is checked against the engine's results.
- Put client documents in `input/` and say **"process input"**. `input/` and `output/` are never uploaded to GitHub.
- **Always review before sending:** check the dates (deadlines that have passed, income years that have ended), the client facts and any `[verify]` items.

## Keeping it current
- A daily check (09:00, Windows Task Scheduler "BD Tax KB update check") watches NBR, bdlaws and other sources. New SROs, rules and Acts appear in `inbox/UPDATE_REPORT.md`, with matches to pending items at the top.
- Say **"Process the update report"** to have new documents read and added to the knowledge base with tests. Bangladesh Bank circulars are checked by hand (its site blocks automated checks): say **"Check Bangladesh Bank circulars"** monthly.
- The busiest time is **June-July** (budget, Finance Act, new SROs): update before advising on a new tax year.

## Limits
- Not modelled: loss carry-forward, tax depreciation schedules, transfer-pricing adjustments, retained-earnings tax, the tobacco surcharge in the company engine.
- Still unconfirmed (offline documents needed): registration-fee and local-government transfer-tax notifications, Model Tax Schedules, how the Tk 20,000 gift-tax limit is applied. Put any of these in `input/` and ask for them to be added.
- Rates change by SRO during the year. For any filing or payment, confirm the current NBR position.

## Useful commands
| Say this | What happens |
|---|---|
| "Update the agent from GitHub" | Pulls the latest knowledge base |
| "Process input" | Reads everything in `input/` |
| "Make a client report" | Builds docx/pdf/xlsx/pptx in `output/` |
| "Process the update report" | Reads new laws found by the daily check and updates the KB |
| "Run the tests" | `python tests/run_all.py` – all should pass |
