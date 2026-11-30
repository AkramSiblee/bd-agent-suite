# Engagements: your clients' working folders

Each client engagement gets its own folder here. Put the client's documents in
its `Input` folders, and collect the results from its `Output` folders.

```
engagements/
  _TEMPLATE_Client_Name_FY2026/     empty template - copy this, don't fill it in
  Client_ABC_FY2026/                one folder per client engagement
    suite.yaml                      which modules run for this engagement
    Folder_Guide.txt                what goes in each Input folder, what comes out of each Output folder
    Input/01_Risk_Assessment/ ... 08_Audit_Prep_Binder/    <- the client's documents
    Output/00_Suite_Index/ ... 08_Audit_Prep_Binder/       <- the results
    Working/                        intermediate files (leave alone)
```

## Start a new client engagement

Choose either way. Both give the same result.

- **Without the command line:** copy `_TEMPLATE_Client_Name_FY2026`, paste it in
  this folder, and rename the copy to the client and year, e.g. `Client_ABC_FY2026`.
  Open `suite.yaml` in it and change `name:`.
- **With the command line:** `audit-suite init Client_ABC_FY2026`.

Then put the client's documents in the matching `Input` sub-folders. `Folder_Guide.txt`
in the engagement folder lists exactly what each one needs. Then run either of these:

```
audit-suite run --home Client_ABC_FY2026        # the engine
/run-engagement Client_ABC_FY2026               # in Claude Code: runs everything and walks you through judgment steps
```

`audit-suite list` shows every engagement in this folder and when it last ran.

## Client confidentiality

- Everything you put in this folder except the empty template's skeleton is excluded from version control (`.gitignore`). Client documents and
  results are never committed or shared with the product's code.
- This folder is ordinary disk storage. If it sits inside a cloud-synced
  drive (OneDrive, Google Drive, Dropbox), client documents sync to that cloud.
  Check that this matches your engagement letters and your firm's data policy.
  If it doesn't, keep engagements on approved storage and point the suite at
  them (`audit-suite run --home D:\Engagements\Client_ABC_FY2026`).
- Archive or delete a client folder under your firm's retention policy when the
  engagement closes. The suite never deletes client documents.
