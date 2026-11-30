# Bangladeshi accounting frameworks

The Financial Reporting Act 2015 set up the **Financial Reporting Council (FRC)** as the authority that adopts
accounting and auditing standards. The FRC adopted IFRS without modification (2020) and ISA (2021). Public
interest entities (PIEs) must apply the FRC-adopted standards. Record the framework per entity in
`Client-Profile.json` (and on the Review workbook's Config & Setup tab). It is confirmed once per client, like
the other Phase 0 settings.

| Framework | Who uses it | Default? |
|---|---|---|
| **IFRS** (as adopted by the FRC) | Public interest entities (listed companies, banks, insurers, financial institutions, and other entities the FRC designates by size or activity), plus private companies that choose it (lenders, foreign parents, group reporting) | **Yes**: the default for a Bangladeshi client unless the client says otherwise. KPMG's *Bangladesh Tax 2026* notes that VAT-registered businesses must prepare financial statements under IFRS and have them audited under ISA |
| **IFRS for SMEs** (ICAB's BFRS for SMEs, 2011, was based on it) | Smaller non-PIE private companies where permitted | No. Use only when the client's current statements are prepared on it ⚠ |
| **Bangladesh Bank formats** (on top of IFRS) | Banks and non-bank financial institutions (Bank Company Act 1991; Bangladesh Bank DFIM circulars) | No. Outside the Wave 1 industry packs |

⚠ The FRC's PIE definition (including any size thresholds) and the status of IFRS for SMEs for non-PIEs must be
confirmed against the current FRC notifications by the firm's quality-control partner before first client use.

## How to identify the framework (Phase 1 triage)

1. **Stated:** the `Accounting Standard` column on `00_Company_Config`, a note on the trial balance, or the
   heading of supplied financial statements ("prepared in accordance with IFRS"). → HIGH.
2. **Indicated by the accounts:**
   - right-of-use asset and lease liability accounts for ordinary office leases → IFRS;
   - goodwill amortisation, all development costs expensed, borrowing costs expensed, no right-of-use assets → IFRS for SMEs;
   - none of these, plus a Bangladeshi company → IFRS. → MEDIUM, confirm once.
3. **Nothing either way** → apply the IFRS default, MEDIUM, and log it.

## Differences that change the numbers

Flag these whenever an IFRS entity is compared or combined with an IFRS for SMEs or US GAAP entity. They are the
Bangladeshi counterpart of the US GAAP / IFRS / Ind AS divergence list in the Review skill's
`locale-and-standards-config.md`.

| Area | IFRS | IFRS for SMEs | Effect on the review or plan |
|---|---|---|---|
| **Leases** | IFRS 16: nearly all leases on the balance sheet as right-of-use assets plus lease liabilities | Section 20: operating leases expensed; no right-of-use asset (the third edition, effective 2027, kept this model) ⚠ | EBITDA is **higher under IFRS**, because rent becomes depreciation plus interest. For **tax**, the ITA 2023 disallows right-of-use depreciation and lease interest and allows the rent paid instead, so taxable income follows the rent under both frameworks |
| **Income taxes** | IAS 12: current plus deferred tax | Section 29: current plus deferred tax | Both require deferred tax; there is no taxes-payable option. The Plan module computes deferred tax from book-versus-tax-depreciation differences |
| **Development costs** | IAS 38: capitalised when criteria are met | Section 18: all research and development expensed | Opex and margin comparisons; check the policy before comparing R&D lines |
| **Goodwill / intangibles** | IAS 36: no goodwill amortisation; annual impairment test | Section 19: goodwill amortised (10 years if life cannot be estimated reliably) | Earnings differ by the amortisation; flag for valuation-support work |
| **Borrowing costs** | IAS 23: capitalised on qualifying assets | Section 25: expensed | Interest and asset cost differ during construction (solar, real estate, manufacturing builds) |
| **Financial instruments** | IFRS 9: fair value categories, expected credit loss model | Sections 11-12: mostly amortised cost; simpler | Investment balances and impairment may differ |
| **Employee benefits** | IAS 19 actuarial valuation of gratuity schemes | Section 28: simplified measurement allowed | Gratuity and provident-fund liabilities (common in Bangladesh) may differ |

## Statutory items to recognise in any framework
- **Workers' Profit Participation Fund (WPPF):** 5% of net profit where the Bangladesh Labour Act 2006 applies
  (rate and thresholds in the tax table). Shown as an expense before income tax.
- **Gratuity and provident fund:** common contractual or statutory obligations; carry them as liabilities, not as notes.
- **Companies Act 1994:** presentation and disclosure requirements for the statutory financial statements ⚠.

## Not-for-profit and NGO entities, for later waves
NGOs registered with the NGO Affairs Bureau and trusts report on fund-accounting bases that this suite does not
yet support. If one arrives, the Review module processes figures but logs a LOW item: "NGO / fund-accounting
presentation not yet supported".

## How each module applies this
- **① Intake:** detect and record the framework per entity, with its tier.
- **② Review:** state the framework on every output; add the lease and goodwill divergence flags when frameworks are mixed.
- **③ Plan:** the framework drives lease presentation (rent versus right-of-use asset depreciation plus interest);
  deferred tax is always on.
- **⑥ QA:** `final_qa.py` accepts IFRS / IFRS for SMEs (and US GAAP / Ind AS for foreign entities) as valid basis statements.

## Sources (research 20 Nov 2026)
- IFRS Foundation, jurisdiction profile: Bangladesh: https://www.ifrs.org/content/dam/ifrs/publications/jurisdictions/pdf-profiles/bangladesh-ifrs-profile.pdf
- FRC Bangladesh presentation to the IFRS Emerging Economies Group (Nov 2025): https://www.ifrs.org/content/dam/ifrs/meetings/2025/november/eeg/ap7-frc-bangladesh-presentation.pdf
- IAS Plus, Bangladesh: https://www.iasplus.com/en/jurisdictions/asia/bangladesh
- KPMG in Bangladesh, *Bangladesh Tax 2026* (IFRS 16 tax treatment; IFRS/ISA requirement under VAT law): https://assets.kpmg.com/content/dam/kpmg/bd/pdf/Tax/Bangladesh_Tax_2026.pdf
