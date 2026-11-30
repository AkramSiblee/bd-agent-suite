# Bangladesh standards pack

**Owner:** ⑥ QA & Compliance module. **Read by:** every module when the client is Bangladeshi
(`Client-Profile.json` country = BD, or the client's input file shows a Bangladeshi entity).

Shared by all modules, so it lives outside any one skill. Built 20 Nov 2026 (replacing the earlier Canada pack);
see the design spec `docs/advisory-suite-design.md` §10.

| File | What it covers | Used by |
|---|---|---|
| `frameworks.md` | IFRS as adopted by the Financial Reporting Council (FRC), IFRS for SMEs: how to identify the framework, and the differences that change the numbers | ① Intake, ② Review, ③ Plan |
| `engagement-standards.md` | ISRS 4410 compilations, ISAE 3400 prospective financial information, International Valuation Standards, ISQM 1, independence (ICAB Code of Ethics, BSEC Corporate Governance Code) | ④ Value, ⑤ Reporting, ⑥ QA |
| `tax-guide.md` | How the Plan and Value modules apply the tax table: company category rates, the cashless reduction, turnover tax, Third Schedule depreciation, WPPF, VAT in working capital, advance tax | ③ Plan, ④ Value |
| `../../config/bangladesh-tax-tables.json` | The dated, cited tax rates themselves | via `scripts/qa/tax_tables.py` |

**Ground rules**
1. Tax rates and thresholds come only from `config/bangladesh-tax-tables.json`, through `scripts/qa/tax_tables.py`.
   Never type a rate into a model or a memo from memory.
2. Standards references in this pack are for orientation. Exact wording in any deliverable comes from the
   firm's approved disclaimer library (`config/firm-profile.json`). Items marked ⚠ must be confirmed by
   the firm's quality-control partner before first client use.
3. The suite never states that an engagement complies with a standard. It provides the structure and wording
   for the firm to apply under its own quality management system.
4. Money is shown in Bangladeshi taka (BDT, "Tk") with international digit grouping (Tk 12,500,000), and the
   fiscal year is the Bangladesh income year (1 July to 30 June) unless the client profile says otherwise.
