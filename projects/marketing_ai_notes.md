# Marketing analytics, segmentation and AI-drafted campaign emails

Projects 10, 11 and 12 of the portfolio. All numbers below come from `mkt_analysis.py`.

**Data:** Customer Personality Analysis (Kaggle, https://www.kaggle.com/datasets/imakash3011/customer-personality-analysis). 2,240 customers of a food retailer: age, income, household, spending by product over the last two years, purchases by channel, and whether they accepted each of six campaigns. Amounts are in the dataset's money units (MU): 3 MU per contact and 11 MU per response (columns Z_CostContact and Z_Revenue). The raw file is not re-published here; download it from Kaggle and run:

```
python3 mkt_analysis.py marketing_campaign.csv output_folder
```

**Cleaning:** 24 missing income, 3 birth year before 1940 (data errors), 1 income outlier (666,666), 4 invalid marital status, 182 duplicate records (same data, different ID) removed. 2,026 customers remain. "Alone" was merged into "Single". Duplicates are removed so that the same customer cannot appear in both the training and the test data.

## 10. Marketing analytics

- Spend over two years: 1,230,699 MU, 607 MU per customer.
- Spend by category: Wine 50.3%, Meat 27.6%, Gold 7.2%, Fish 6.1%, Sweets 4.5%, Fruit 4.3%.
- Purchases by channel: Store 46.1%, Web 32.7%, Catalogue 21.3%. Discount purchases equal 18.6% of channel purchases.
- Campaign response: Campaign 1 6.5%, Campaign 2 1.3%, Campaign 3 7.5%, Campaign 4 7.7%, Campaign 5 7.2%, Last campaign 15.3%.
- Last campaign: 2,026 contacted, 310 responses. Cost 6,078 MU, revenue 3,410 MU, result -2,668 MU. Break-even response rate: 27.3%.
- Response by earlier campaigns accepted: 0: 8.6% (1601 customers), 1: 31.2% (301 customers), 2+: 63.7% (124 customers).
- Response by income: <30k: 11.0%, 30–50k: 12.1%, 50–70k: 11.1%, 70k+: 28.2%.

## 11. Segmentation and response prediction

**Segments:** k-means (4 clusters) on income, spend (log), number of purchases, recency, children at home, web visits per month and deal purchases, all standardised. Silhouette scores: k=2: 0.334, k=3: 0.303, k=4: 0.267, k=5: 0.222, k=6: 0.218. Two clusters score best but only split high from low spenders; four give groups marketing can use.

| Segment | Customers | Share of spend | Income MU | Spend MU | Children | Deal purchases | Last response |
|---|---:|---:|---:|---:|---:|---:|---:|
| Premium buyers | 456 (22.5%) | 49.6% | 77,921 | 1,340 | 0.1 | 1.0 | 28.3% |
| Mid-income regulars | 535 (26.4%) | 35.5% | 60,073 | 816 | 1.0 | 2.5 | 11.4% |
| Deal-seeking families | 211 (10.4%) | 9.9% | 50,521 | 575 | 1.6 | 6.6 | 18.0% |
| Low-spend budget | 824 (40.7%) | 5.0% | 32,859 | 75 | 1.2 | 1.9 | 10.0% |

**Response model:** predicts whether a customer accepts the last campaign, using demographics, spending, channels, tenure, recency and earlier campaign answers. 5-fold cross-validated AUC: logistic regression 0.89, gradient boosting 0.897. I kept logistic regression: almost the same accuracy and much easier to explain. On a 30% test set (608 customers it never saw) the AUC is 0.877.

| Contact | Response in this tenth | Responders reached | Campaign result MU (cumulative) |
|---|---:|---:|---:|
| Top 10% | 70.5% | 46.2% | +290 |
| Top 20% | 32.8% | 67.7% | +327 |
| Top 30% | 13.1% | 76.3% | +232 |
| Top 40% | 18.0% | 88.2% | +170 |
| Top 50% | 6.7% | 92.5% | +34 |
| Top 60% | 6.6% | 96.8% | -105 |
| Top 70% | 3.3% | 98.9% | -266 |
| Top 80% | 1.6% | 100.0% | -438 |
| Top 90% | 0.0% | 100.0% | -621 |
| Top 100% | 0.0% | 100.0% | -801 |

Contacting everyone in the test group: -801 MU. Contacting only the top 20%: +327 MU, reaching 67.7% of responders with a 51.6% response rate.

**Robustness:** one small test set can be lucky, so the split was repeated 20 times. AUC: 0.853–0.91. Top 20% reached 60.2–75.3% of responders and made +250 to +404 MU every time, against about -801 MU for contacting everyone.

Signals that raise the chance of responding: earlier campaigns accepted, time as a customer, PhD, meat spending, master's degree. Signals that lower it: days since last purchase, living as a couple, store purchases, children at home, wine spending.

Limits: the data show association, not cause. A real campaign should keep a random control group.

## 12. AI-drafted campaign emails (n8n)

`n8n_segment_emails.json` (import into n8n; add your OpenAI and Gmail credentials):
1. Manual start when a campaign is planned.
2. Download `campaign_brief.csv` (one row per segment: facts, number of customers the model selected, offer, tone).
3. Read the CSV.
4. Code step builds a short brief per segment. Only these facts can be used.
5. AI step (gpt-4o-mini) writes subject (max 8 words) and body (max 90 words) as JSON. It may not invent prices, discounts or deadlines, and it never sees personal data.
6. Code step checks length and flags any discount that is not part of the offer.
7. Each email is saved as a Gmail draft, with the check result in the subject, for a person to review. Nothing is sent automatically.

The model selected 406 customers (top 20% by predicted response) for the next campaign.

### Example drafts

**Premium buyers** (offer: Early access to the new wine and gourmet selection, no discount)
Subject: First look at our new wine selection
> Hi {first_name}, our new wine and gourmet selection is here, and we'd like you to see it before anyone else. You know our wines and meats well, so we think you'll find a few new favourites. Take a look and save the ones you like. [See the new selection]

**Mid-income regulars** (offer: Recommendations based on their wine and meat purchases, plus double loyalty points this month)
Subject: Picked for you, with double points
> Hi {first_name}, we've chosen a few wines and meat cuts that go well with what you usually buy. This month every purchase earns double loyalty points, online or in store. A good moment to try something new. [See your recommendations]

**Deal-seeking families** (offer: Family bundle with 10% off for one week)
Subject: Family bundle, 10% off this week
> Hi {first_name}, our family bundle puts wine, meat and other favourites for the week in one order, and for one week it's 10% off. Order online or pick it up in store. [Get the family bundle]

**Low-spend budget** (offer: Small welcome-back voucher of 5 MU on the next order)
Subject: A small thank-you from us
> Hi {first_name}, it's been a while and we'd love to see you again. Here is a 5 MU voucher for your next order, online or in store. [Use my voucher]

---

## How to explain it in an interview (short version)

- **Problem:** the shop sent the same campaign to everyone. Only 15.3% answered, below the 27.3% needed to cover the cost, so it lost money.
- **What I did:** cleaned the data, found four customer groups, built a simple model that ranks customers by how likely they are to answer, and set up an n8n workflow where AI drafts a different email for each group.
- **Result:** on customers the model had not seen, contacting the top 20% reached about two thirds of the people who answered and turned a loss into a profit, in all 20 test splits.
- **Why it matters for you:** fewer wasted contacts, a message that fits each group, and a person still approves everything before it goes out.
- **What I would do next:** test it on a real campaign with a control group, and check the margin of each offer.
