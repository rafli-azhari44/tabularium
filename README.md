# TABULARIUM: Data Protection Governance Simulation (Indonesian multifinance)

English | [Bahasa Indonesia](README.id.md)

Portfolio project simulating the first month in a Data Protection Governance Staff role at a fictional vehicle-financing company (PT Kirana Laju Finance). All companies, people, vendors and figures are synthetic. The workbook and the monthly report are written in Indonesian, as internal documents of an Indonesian company would be.

## What I did
- **T1, data subject requests:** cleaned 639 log rows from July to September 2026 (duplicates and invalid records excluded) and audited the requests against the 3 x 24-hour deadlines in Law 27/2022 on Personal Data Protection (UU PDP), counted as 72 calendar hours from receipt. 136 of the 544 requests with a statutory deadline (25.0%) missed it. The breach rate was 52.4% for requests received at branches, against 15.0% for other channels, and 48.7% for requests received from Friday 15:00 through Sunday.
- **T2, access review:** checked 519 core-system accounts against HR data and the role matrix for leavers and bulk-export rights. Found 19 active accounts of former employees (6 with logins after the exit date, escalated as suspected unauthorized access) and 7 active accounts with bulk export enabled although their role does not allow it.
- **T3, telemarketing:** checked 4,067 calls against Article 39 of OJK Regulation 22/2023 on Consumer and Public Protection in the Financial Services Sector (POJK 22/2023): consent and its withdrawal (39(1) and 39(3)), calling days and hours (39(4)(a)) and call recording (39(5)). 125 calls were flagged under at least one rule. The outsourced telemarketing vendor made 1,878 of the 4,067 calls but 69 of the 125 flagged calls. National holidays and the exception for calls made with the customer's consent or at the customer's request are not recorded in the synthetic data, so holiday calls were not checked and all 29 calls outside the allowed days and hours were counted as findings.
- **T4, risk register:** six risks written as cause, event and consequence, scored inherent and residual on a 5x5 matrix with a heat map.
- **T6, training, culture and reporting:** completion and quiz analysis for 435 employees (84.6% completed the training and 88.9% of them passed), a three-activity data-awareness program, an action plan, a proposed redesign of the data subject request procedure with a PDCA pilot plan, and a monthly management report. The weakest quiz item (40.5% correct) asked when the 3 x 24-hour deadline starts for a request received at a branch, consistent with the branch delays in T1.

Planned next: T5 readiness gap assessment for Government Regulation 33/2026 (PP 33/2026), the implementing regulation of UU PDP, which takes effect on 16 January 2027; the remaining T2 and T3 checks; and modules on RoPA and DPIA screening, breach notification readiness, and vendor and processor review.

## Validation
Core tickets T1 to T3: detected 308 of 308 ground-truth cases across 12 checks (recall 100.0%) with 0 false positives (precision 100.0%). All 12 submitted summary metrics (deadline, training and telemarketing figures) matched the answer key. Full results: [findings/validation_report.md](findings/validation_report.md)

## Tools
Excel 2019 (tables with helper columns, PivotTables and PivotCharts, INDEX/MATCH, COUNTIFS, data validation), Word, Python standard library (data generator and validator).

## Repository map
- `data/raw/`: synthetic datasets (seed 42)
- `data/_answer_key/`: ground truth, used only for validation
- `workbook/`: analysis workbook (findings log, risk register, heat map, KPI dashboard, action and culture plans)
- `report/`: monthly report (PDF) and report template
- `findings/`: exported check results and `validation_report.md`
- `sql/`: optional DuckDB cross-check (not run in this version)

## What I got wrong first
- I exported two access-review files while the filter was off, so all 519 account IDs were submitted and the validator flagged 1,012 false positives (precision 15.3%). I now check the record count in the status bar before every export.
- The first two action items had target dates earlier than the report date, so the report would have shown them as overdue on the day it was issued. This was caught in review. I moved both dates after the report date and now check every target date against it.
- A word that was not a cell address, typed into Excel's Name Box, silently created a stray named range. It was caught in review, and I removed it in Name Manager before publishing.

## Disclaimer
This is a portfolio simulation. PT Kirana Laju Finance and all people, vendors, and figures in this repository are fictional and generated as synthetic data (seed 42). The project is not affiliated with any real company, and any resemblance to real names is coincidental. Nothing here is legal advice.

## Legal references and corrections
References to UU PDP and POJK 22/2023 in the findings log, risk register and monthly report were checked against the official texts as of 12 November 2026:
- UU 27/2022: [official text, JDIH Kemenkeu](https://jdih.kemenkeu.go.id/download/46c17b53-4a45-411c-9b76-c6799e5769fc/UU_Nomor_27_Tahun_2022%20Perlindungan%20Data%20Pribadi.pdf)
- POJK 22/2023: [official text, OJK](https://www.ojk.go.id/id/regulasi/Documents/Pages/Pelindungan-Konsumen-dan-Masyarakat-di-Sektor-Jasa-Keuangan/POJK%2022%20Tahun%202023%20Pelindungan%20Konsumen%20dan%20Masyarakat%20di%20Sektor%20Jasa%20Keuangan.pdf)

Constitutional Court decisions on UU PDP were checked on the same date. Of those found, only Decision 151/PUU-XXII/2024 was granted. It concerns Article 53 (appointing a data protection officer), which is cited only in the unfinished Gap_PP33 sheet, together with that decision.

[OJK Regulation 38/2025 (POJK 38/2025)](https://ojk.go.id/id/regulasi/Pages/POJK-38-Tahun-2025-Gugatan-oleh-OJK-untuk-Pelindungan-Konsumen-di-Sektor-Jasa-Keuangan.aspx), in force since 22 December 2025, revoked Article 98(1)(b), Article 99 and Article 100 of POJK 22/2023. None of these articles is cited in this project. 

PP 33/2026 article numbers in the workbook, mostly in the Gap_PP33 sheet, come from secondary summaries and have not yet been checked against the official text.

English names of Indonesian regulations in this repository are informal translations. Only the Indonesian texts are official, so refer to them for the legal meaning.

If you spot an inaccurate or outdated reference, please open an issue in this repository. Every correction is logged in CHANGELOG.md with its date.

## Authorship
The project blueprint, synthetic data generator, validation script, path-cleaning script, SQL cross-check and report template were prepared with AI assistance. I carried out the analysis in Excel, exported and validated the results, and logged the findings. The narrative text of the findings, risk register, culture plan, action plan, monthly report and this README (in both languages) was drafted with AI assistance, and I added it to the workbook, the report and this repository. Before publishing, I cross-checked the action plan in the workbook against the report. The legal reference check was carried out with AI assistance against the official texts linked above.

## License
Code (`*.py`, `*.sql`) is released under the MIT License (see LICENSE). Documents and synthetic data are released under CC BY 4.0. Full regulation texts are not included in this repository; UU PDP and POJK 22/2023 are linked to their official sources above.