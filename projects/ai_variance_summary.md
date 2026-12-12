# Automated budget variance report with AI: how it works

**Data:** Italy, state budget 2025. For each ministry, final appropriations (previsioni definitive) are compared with actual commitments (impegni). Figures are spese finali, competenza basis, in € million. Source: Camera dei deputati, Dossier *Rendiconto 2025 – Assestamento 2026* (BI0295, 14 July 2026). See `italy_budget_2025.csv`.

**Workflow (`n8n_variance_report.json`, import into n8n):**
1. A schedule trigger checks for new data once a month.
2. The workflow downloads the budget CSV.
3. A code step calculates, for each ministry, the variance in € and %, the execution rate and the change against last year. It sorts ministries by size of variance and flags any ministry more than 5% off its budget.
4. An AI step writes a short management summary. It may only use the calculated numbers, and it lists questions to check instead of guessing causes.
5. The summary is emailed to the finance team.

**Why:** A variance commentary usually takes hours of copying numbers and writing the same kind of text. Here the numbers are calculated the same way every time, and a person only reviews and edits the draft.

---

## Calculated results (from step 3)

| Ministry | Final budget €m | Actual €m | Variance €m | Variance % | Execution |
|---|---:|---:|---:|---:|---:|
| Labour and social policies | 194,206 | 174,768 | −19,438 | −10.0% | 90.0% |
| Economy and finance | 540,441 | 526,977 | −13,464 | −2.5% | 97.5% |
| Defence | 35,519 | 34,248 | −1,271 | −3.6% | 96.4% |
| Interior | 34,941 | 33,813 | −1,128 | −3.2% | 96.8% |
| Justice | 12,639 | 11,513 | −1,126 | −8.9% | 91.1% |

Total, 15 ministries: final budget €941,566m, actual €902,960m, variance −€38,606m (−4.1%), execution rate 95.9%.
Ministries flagged above 5%: Labour and social policies; Justice; Health; Culture; Foreign affairs; Tourism.

## Example output of the AI step (draft, reviewed before sending)

- In 2025, commitments were €38.6bn (4.1%) below the final budget, an execution rate of 95.9%.
- Labour and social policies accounts for half of the gap: −€19.4bn (−10.0%). Its commitments were also €13.8bn lower than in 2024.
- Economy and finance is €13.5bn under budget. That is only 2.5% because its budget is so large.
- Justice and Health both used about 91% of their budgets (−8.9% each).
- Six ministries are more than 5% below budget. No ministry spent more than its final budget.

**Questions for the budget offices**
1. Labour: is the gap from lower demand for benefits, or from measures that started later than planned?
2. Justice and Health: which programmes left funds unused, and will they be carried over or cancelled?
3. Are the same ministries under budget every year? If so, should their forecasts be set lower?

*Note: "actual" here means commitments (impegni), not cash payments. A gap against budget means funds were not committed. It does not by itself mean savings or inefficiency.*
