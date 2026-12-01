# Data folder

One folder per client or test dataset, each with the same two subfolders:

```
data/
├── CLNT-1/
│   ├── Input/    <- drop this cycle's ONE input file here
│   └── Output/   <- the review writes every deliverable here
├── TEST-BD-Sample-FY2026/      <- Bangladesh practice client (start here)
│   ├── Client-Profile.json
│   ├── Input/
│   └── Output/
├── TEST-Meridian-FY2025/       <- international example (USD, calendar year)
│   ├── Input/
│   └── Output/
└── TEST-Halcyon-FY2025/        <- complex stress test
    ├── Input/
    └── Output/
```

- **New client:** create `<CLIENT>/Input` and `<CLIENT>/Output`, then set `"active_client": "<CLIENT>"` in
  `config/data-paths.json` (or just tell Claude which client to run).
- **Older inputs and runs** go in `_archive` subfolders. The pipeline ignores anything starting with `_`, so
  `Input/` still holds exactly one live file.
- **Practice client:** `TEST-BD-Sample-FY2026` takes `sample-data/bd-sample-test-data/Business_Review_BD_Sample_Input_FY2026.xlsx`
  in `Input/` and a `Client-Profile.json` next to it (non-listed company, not cashless, WPPF applies, IFRS, income year
  from July, standard VAT). To recreate it: make the two folders, copy that one file in, and copy the profile from
  `config/client-profile.template.json` with those values. Answer key: `sample-data/answer-keys/BD_Sample_Answer_Key_FY2026.xlsx`
  (never put it in `Input/`).
- Everything in this folder except this README is ignored by git: client data never gets committed.
