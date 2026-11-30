# What's new in the BD Audit Prep Agent

## 0.1.1
- Journal-entry screen on Bangladesh ledgers: weekend (Friday-Saturday) and public-holiday postings are now tested
  on the posting date even when the ledger has no posting times; routine postings the engagement excludes (for
  example monthly system depreciation) are left out, as in the binder; one-line ledger extracts and a ledger without
  an approver column no longer make every entry "High". On the Bangladesh sample: 75 flagged entries instead of all
  383, with the planted Friday, Saturday, Victory Day and Independence Day postings caught.
- The workpaper and Word report now state the data gaps up front (incomplete holiday calendar, entries left out,
  missing approver or time data) and no longer list one warning per entry or print "nan".
- A ledger with a missing column or unreadable dates now stops with a clear message; dd/mm/yyyy dates are read
  correctly.
- Each module now runs this agent's own code even if another edition of the audit suite is installed on the computer.

## 0.1.0
- First release as a plugin of the BD Agent Suite. Installs into its own folder with `/bd-audit-prep-agent:setup`;
  updates arrive automatically.
- Eight modules for external audits in Bangladesh: ISA 315 risk memo, ISA 240 fraud brainstorming, PBC list and client
  chase (with NBR, VAT, RJSC and Bangladesh Bank request items), confirmations, IFRS 16 leases, IFRS 15 revenue
  contracts, a 15-rule journal-entry screen and the indexed audit binder.
- Bangladesh settings: Friday-Saturday weekend, Bangladesh public holiday calendars, BDT, the 30 June year-end; lakh and
  crore amounts are read from client files (reports show amounts with standard grouping). Bank confirmations ask for the
  firm's own format.
- Practice engagements: a Bangladesh sample (binder and journal-entry screen) and the original (UK) sample with files for
  every module. Risk memo, fraud brainstorming, PBC, confirmations, leases and revenue run on the firm's own Bangladesh
  client files; Bangladesh sample files for those modules are planned.
