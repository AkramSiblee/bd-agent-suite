# Bangla memos and decks (owner-managed clients)

Many owner-managers read Bangla more comfortably than English. Any memo or deck can be written in Bangla: the figures
are the same; only the wording, the digits and the number grouping change.

## Switching a client to Bangla
- Per client: in `<client>/Client-Profile.json` set `"report_language": "bn"`. Optional:
  - `report_numerals`: `bangla` (default for Bangla) or `latin`;
  - `report_grouping`: `lakh` (default for Bangla: ১২,৫০,০০০; large amounts in crore, ১৬২.১ কোটি) or
    `international`.
- Per run: `--lang bn` (or `--lang en`) overrides the profile.
- Bangla files carry a `_BN` suffix (for example `2027-5Y-Plan_5Y_Memo_BDT_BN.docx`), so the English and Bangla
  versions can sit side by side.

## What is translated today
| Deliverable | Bangla |
|---|---|
| 5-year model memo and deck (`scripts/report/model5y_report.py`) | Yes. Industry text is translated for retail / e-commerce; KPI labels and checks for all 11 industries. Other industries' overview text prints in English and is listed as untranslated. |
| Review memo and deck (written by Claude each cycle) | Yes, by instruction: see the business-review skill, "Report language" |
| Plan memo / deck, Value memo / deck, 13-week cash flow, lender package, bank credit pack | Not yet (English). The same `tr()` layer applies when they are converted. |
| Excel workbooks | English (formulas, tab names and the bank's ICRRS fields stay as the bank and the firm expect) |

## How it works (for whoever extends it)
- `scripts/report/i18n.py`:
  - `Lang.tr("English template {x}", x=...)` looks the template up in `config/report-language/bn.json`.
  - A missing template prints in English and is listed as untranslated; the report prints that list and records it
    in the manifest.
  - Numbers go through `L.money`, `L.big`, `L.pct`, `L.x` and `L.fy`, never through f-strings, so the digits and
    grouping follow the client's settings.
- Kits (`docx_kit.MemoDoc(profile, lang=L)`, `pptx_kit.Deck(profile, footer, lang=L)`):
  - Word and PowerPoint treat Bangla as a complex script. It uses its own font (`cs`), size (`szCs`), bold (`bCs`)
    and italic (`iCs`) settings.
  - Unless the kits set those settings, Bangla text loses its bold and may fall back to a wrong font.
  - When saving, the kits set them on every run in schema order. The font is `doc.bangla_font` / `deck.bangla_font`
    in `config/firm-profile.json`, default Nirmala UI. Nirmala UI ships with Windows 10 and 11. On a Mac, install a
    Bangla font (Noto Sans Bengali, Kalpurush or SolaimanLipi) and name it there.
- Charts in Bangla decks plot crore. Axis numbers stay in Latin digits, because Excel number formats cannot show
  Bangla digits.
- Currency shows as টাকা in Bangla text; file names keep BDT.
- The stamp line ("Prepared by: … module") stays in English. It is what `check_attribution.py` reads.

## Disclaimers
- The firm's approved English disclaimers govern. `config/firm-profile.json` → `disclaimers_bn` holds draft Bangla
  versions.
- Until the quality-control partner approves them (`disclaimers_bn_approved_by` / `_on`), each Bangla disclaimer is
  followed by "[ইংরেজি মূল পাঠ, যা প্রযোজ্য: <English text>]".
- After approval, the Bangla text stands alone.

## Review status of the wording
- `config/report-language/bn.json` was drafted by the agent. Its `_meta.status` says DRAFT until a Bangla-speaking
  chartered accountant reviews it and fills in `reviewed_by` / `reviewed_on`.
- Corrections go straight into that file. The keys are the English templates, and `{placeholders}` must stay
  unchanged.

## Terms used (keep them consistent across reports)
| English | Bangla |
|---|---|
| Revenue | রাজস্ব |
| Gross profit | মোট মুনাফা |
| Net income | নিট মুনাফা |
| Free cash flow | মুক্ত নগদ প্রবাহ |
| Cash | নগদ |
| Funded debt | সুদবাহী ঋণ |
| Revolver (OD / CC line) | চলতি মূলধন ঋণ |
| Covenant | ঋণচুক্তির শর্ত |
| Scenario: Base / Downside / Upside | পরিস্থিতি: ভিত্তি / নিম্নমুখী / ঊর্ধ্বমুখী |
| Projection / Forecast | প্রক্ষেপণ / পূর্বাভাস |
| Valuation support | মূল্যায়ন সহায়তা |
| Equity value | ইক্যুইটি মূল্য |
| Driver | চালক |
| Source / Confidence | উৎস / আস্থা |
| Turnover tax | টার্নওভার কর |
| Third Schedule tax depreciation | তৃতীয় তফসিলের কর-অবচয় |
| Working capital | চলতি মূলধন |
| Inventory | মজুদ |
| Receivables | প্রাপ্য |
| Payables | প্রদেয় |
| Balance sheet | স্থিতিপত্র |
| Income year 2027-28 | ২০২৭-২৮ অর্থবছর |
| Restricted distribution | সীমিত বিতরণ |
| Budget | বাজেট |
| Actual | প্রকৃত |
| Variance | পার্থক্য |
| Prior year | পূর্ববর্তী বছর |

Acronyms Bangladeshi bankers and accountants use as they are stay in Latin letters: EBITDA, DSCR, WACC, DCF, FCF,
IFRS, KPI, VAT, WPPF, ICRRS.
