# -*- coding: utf-8 -*-
"""Marketing analytics, customer segmentation and campaign response prediction.
Data: Kaggle 'Customer Personality Analysis' (marketing_campaign.csv, tab separated).
Usage: python3 mkt_analysis.py <path to marketing_campaign.csv> <output folder>
"""
import sys, json
import numpy as np, pandas as pd
from sklearn.preprocessing import StandardScaler
from sklearn.cluster import KMeans
from sklearn.metrics import silhouette_score, roc_auc_score
from sklearn.linear_model import LogisticRegression
from sklearn.ensemble import GradientBoostingClassifier
from sklearn.model_selection import StratifiedKFold, cross_val_score, train_test_split
from sklearn.pipeline import make_pipeline

SRC, OUT = sys.argv[1], sys.argv[2]
R = {}  # every number that goes on the page

# ---------- 1. Load and clean ----------
raw = pd.read_csv(SRC, sep="\t")
R["rows_raw"] = len(raw)
d = raw.copy()
d["Dt_Customer"] = pd.to_datetime(d["Dt_Customer"], format="%d-%m-%Y")
steps = {}
n = len(d); d = d[d["Income"].notna()]; steps["missing income"] = n - len(d)
n = len(d); d = d[d["Year_Birth"] >= 1940]; steps["birth year before 1940 (data errors)"] = n - len(d)
n = len(d); d = d[d["Income"] < 200000]; steps["income outlier (666,666)"] = n - len(d)
n = len(d); d = d[~d["Marital_Status"].isin(["Absurd", "YOLO"])]; steps["invalid marital status"] = n - len(d)
# identical customers recorded twice under different IDs: keep one, otherwise copies can sit in both training and test data
n = len(d); d = d[~d.drop(columns="ID").duplicated()]; steps["duplicate records (same data, different ID)"] = n - len(d)
d["Marital_Status"] = d["Marital_Status"].replace({"Alone": "Single"})
R["cleaning"] = steps; R["rows_clean"] = len(d)

MNT = {"MntWines": "Wine", "MntMeatProducts": "Meat", "MntGoldProds": "Gold", "MntFishProducts": "Fish",
       "MntSweetProducts": "Sweets", "MntFruits": "Fruit"}
CH = {"NumStorePurchases": "Store", "NumWebPurchases": "Web", "NumCatalogPurchases": "Catalogue"}
CMP = ["AcceptedCmp1", "AcceptedCmp2", "AcceptedCmp3", "AcceptedCmp4", "AcceptedCmp5", "Response"]
ref = d["Dt_Customer"].max()
d["Age"] = 2014 - d["Year_Birth"]                      # data end in 2014
d["Children"] = d["Kidhome"] + d["Teenhome"]
d["Spend"] = d[list(MNT)].sum(axis=1)
d["Purchases"] = d[list(CH)].sum(axis=1)
d["TenureDays"] = (ref - d["Dt_Customer"]).dt.days
d["PrevAccepted"] = d[CMP[:5]].sum(axis=1)
d["IncomeBand"] = pd.cut(d["Income"], [0, 30000, 50000, 70000, 200000],
                         labels=["<30k", "30–50k", "50–70k", "70k+"])

# ---------- 2. Marketing analytics ----------
R["customers"] = len(d)
R["total_spend"] = int(d["Spend"].sum())
R["avg_spend"] = round(d["Spend"].mean(), 0)
cat = d[list(MNT)].sum().rename(MNT).sort_values(ascending=False)
R["category_share"] = {k: round(v / cat.sum() * 100, 1) for k, v in cat.items()}
ch = d[list(CH)].sum().rename(CH)
R["channel_share"] = {k: round(v / ch.sum() * 100, 1) for k, v in ch.items()}
R["deal_share"] = round(d["NumDealsPurchases"].sum() / ch.sum() * 100, 1)
R["campaign_rate"] = {c.replace("AcceptedCmp", "Campaign ").replace("Response", "Last campaign"):
                      round(d[c].mean() * 100, 1) for c in CMP}
R["accepted_any_before"] = round((d["PrevAccepted"] > 0).mean() * 100, 1)
by_prev = d.groupby(d["PrevAccepted"].clip(upper=2))["Response"].agg(["mean", "size"])
R["response_by_prev"] = {("0" if i == 0 else "1" if i == 1 else "2+"): [round(m * 100, 1), int(s)]
                         for i, (m, s) in by_prev.iterrows()}
inc = d.groupby("IncomeBand", observed=True).agg(customers=("ID", "size"), avg_spend=("Spend", "mean"),
                                                  response=("Response", "mean"))
R["by_income"] = {str(k): [int(r.customers), round(r.avg_spend), round(r.response * 100, 1)] for k, r in inc.iterrows()}
kid = d.groupby(d["Children"].clip(upper=2))[["Spend", "Response"]].mean()
R["by_children"] = {("0" if i == 0 else "1" if i == 1 else "2+"): [round(r.Spend), round(r.Response * 100, 1)]
                    for i, r in kid.iterrows()}
# Last campaign economics: every customer was contacted (Z_CostContact = 3, Z_Revenue = 11 per response)
cost, rev = int(d["Z_CostContact"].iloc[0]), int(d["Z_Revenue"].iloc[0])
resp = int(d["Response"].sum())
R["cost_contact"], R["rev_response"] = cost, rev
R["last_campaign"] = dict(contacted=len(d), responses=resp, rate=round(resp / len(d) * 100, 1),
                          cost=len(d) * cost, revenue=resp * rev, profit=resp * rev - len(d) * cost)
R["break_even_rate"] = round(cost / rev * 100, 1)

# ---------- 3. Segmentation ----------
seg_cols = ["Income", "Spend", "Purchases", "Recency", "Children", "NumWebVisitsMonth", "NumDealsPurchases"]
X = d[seg_cols].copy(); X["Spend"] = np.log1p(X["Spend"])
Xs = StandardScaler().fit_transform(X)
sil = {k: round(silhouette_score(Xs, KMeans(k, n_init=20, random_state=7).fit_predict(Xs)), 3) for k in range(2, 7)}
R["silhouette"] = sil
K = 4  # chosen for business use: k=2 scores highest but only splits high/low spenders
km = KMeans(K, n_init=20, random_state=7).fit(Xs)
d["Cluster"] = km.labels_
prof = d.groupby("Cluster").agg(customers=("ID", "size"), income=("Income", "mean"), spend=("Spend", "mean"),
                                purchases=("Purchases", "mean"), recency=("Recency", "mean"),
                                children=("Children", "mean"), web_visits=("NumWebVisitsMonth", "mean"),
                                deals=("NumDealsPurchases", "mean"), response=("Response", "mean"),
                                wine=("MntWines", "mean"), meat=("MntMeatProducts", "mean"),
                                web=("NumWebPurchases", "mean"), store=("NumStorePurchases", "mean"),
                                catalogue=("NumCatalogPurchases", "mean"))
# name clusters from their profile, by spend rank
order = prof["spend"].sort_values(ascending=False).index.tolist()
NAMES = ["Premium buyers", "Mid-income regulars", "Deal-seeking families", "Low-spend budget"]
names = {c: NAMES[i] for i, c in enumerate(order)}
# sanity checks so the names always match the profiles
pp = prof.loc[order]
assert pp.iloc[0].children < 0.5 and pp.iloc[0].income == pp.income.max()
assert pp.iloc[2].deals == pp.deals.max() and pp.iloc[2].children == pp.children.max()
assert pp.iloc[3].spend == pp.spend.min()
d["Segment"] = d["Cluster"].map(names)
prof.index = prof.index.map(names); prof = prof.loc[[names[c] for c in order]]
R["segments"] = {s: {k: (int(v) if k == "customers" else round(float(v) * (100 if k == "response" else 1), 1))
                     for k, v in r.items()} for s, r in prof.iterrows()}
for s in R["segments"]:
    R["segments"][s]["share_customers"] = round(R["segments"][s]["customers"] / len(d) * 100, 1)
    R["segments"][s]["share_spend"] = round(d.loc[d.Segment == s, "Spend"].sum() / d["Spend"].sum() * 100, 1)

# ---------- 4. Response prediction ----------
feat = ["Income", "Age", "Children", "Recency", "Spend", "Purchases", "NumDealsPurchases", "NumWebVisitsMonth",
        "NumWebPurchases", "NumCatalogPurchases", "NumStorePurchases", "TenureDays", "PrevAccepted",
        "AcceptedCmp1", "AcceptedCmp3", "AcceptedCmp4", "AcceptedCmp5", "Complain",
        "MntWines", "MntMeatProducts", "MntGoldProds"]
edu = pd.get_dummies(d["Education"], prefix="Edu", drop_first=True, dtype=int)
mar = (d["Marital_Status"].isin(["Married", "Together"])).astype(int).rename("Couple")
Xm = pd.concat([d[feat], edu, mar], axis=1); y = d["Response"]
cv = StratifiedKFold(5, shuffle=True, random_state=7)
logit = make_pipeline(StandardScaler(), LogisticRegression(max_iter=2000, C=0.5))
gb = GradientBoostingClassifier(random_state=7, n_estimators=200, max_depth=2, learning_rate=0.05)
R["cv_auc"] = {"Logistic regression": round(cross_val_score(logit, Xm, y, cv=cv, scoring="roc_auc").mean(), 3),
               "Gradient boosting": round(cross_val_score(gb, Xm, y, cv=cv, scoring="roc_auc").mean(), 3)}
# Prefer the simpler, explainable model unless the complex one is clearly better (> 0.01 AUC)
best_name = "Gradient boosting" if R["cv_auc"]["Gradient boosting"] - R["cv_auc"]["Logistic regression"] > 0.01 else "Logistic regression"
best = logit if best_name == "Logistic regression" else gb
R["model"] = best_name
Xtr, Xte, ytr, yte = train_test_split(Xm, y, test_size=0.3, stratify=y, random_state=7)
best.fit(Xtr, ytr); p = best.predict_proba(Xte)[:, 1]
R["holdout_auc"] = round(roc_auc_score(yte, p), 3); R["holdout_n"] = len(yte)
t = pd.DataFrame({"p": p, "y": yte.values}).sort_values("p", ascending=False).reset_index(drop=True)
t["decile"] = np.arange(len(t)) * 10 // len(t) + 1
dec = t.groupby("decile").agg(n=("y", "size"), resp=("y", "sum"))
dec["rate"] = dec.resp / dec.n * 100
dec["cum_capture"] = dec.resp.cumsum() / dec.resp.sum() * 100
dec["cum_profit"] = (dec.resp * rev - dec.n * cost).cumsum()
R["deciles"] = {int(i): [int(r.n), int(r.resp), round(r.rate, 1), round(r.cum_capture, 1), int(r.cum_profit)]
                for i, r in dec.iterrows()}
R["holdout_all"] = dict(n=len(t), resp=int(t.y.sum()), profit=int(t.y.sum() * rev - len(t) * cost))
bestk = int(dec["cum_profit"].idxmax())
R["best_target"] = dict(top_pct=bestk * 10, profit=int(dec.loc[bestk, "cum_profit"]),
                        capture=round(dec.loc[bestk, "cum_capture"], 1),
                        rate=round(dec.loc[:bestk, "resp"].sum() / dec.loc[:bestk, "n"].sum() * 100, 1),
                        contacts=int(dec.loc[:bestk, "n"].sum()))
# robustness: repeat the split 20 times, because one small test set can be lucky
rb = []
for seed in range(20):
    a, b, c, e = train_test_split(Xm, y, test_size=0.3, stratify=y, random_state=seed)
    pr = make_pipeline(StandardScaler(), LogisticRegression(max_iter=2000, C=0.5)).fit(a, c).predict_proba(b)[:, 1]
    tt = pd.DataFrame({"p": pr, "y": e.values}).sort_values("p", ascending=False); k = int(round(len(tt) * 0.2)); top = tt.head(k)
    rb.append([roc_auc_score(e, pr), top.y.sum() / tt.y.sum() * 100, top.y.sum() * rev - k * cost, tt.y.sum() * rev - len(tt) * cost])
rb = np.array(rb)
R["robust"] = dict(auc_min=round(rb[:, 0].min(), 3), auc_max=round(rb[:, 0].max(), 3), capture_min=round(rb[:, 1].min(), 1),
                   capture_max=round(rb[:, 1].max(), 1), profit_min=int(rb[:, 2].min()), profit_max=int(rb[:, 2].max()),
                   all_profit=int(rb[:, 3].mean()))
# drivers (standardised logistic coefficients, fitted on all data, for explanation only)
lg = make_pipeline(StandardScaler(), LogisticRegression(max_iter=2000, C=0.5)).fit(Xm, y)
co = pd.Series(lg[-1].coef_[0], index=Xm.columns).sort_values()
R["drivers_up"] = {k: round(v, 2) for k, v in co.tail(5)[::-1].items()}
R["drivers_down"] = {k: round(v, 2) for k, v in co.head(5).items()}


# ---------- 4b. Who to contact next time: score every customer, pick the top 20% ----------
d["Score"] = lg.predict_proba(Xm)[:, 1]
cut = d["Score"].quantile(0.8)
d["Contact"] = (d["Score"] >= cut).astype(int)
OFFER = {
 "Premium buyers": ("Early access to the new wine and gourmet selection, no discount", "warm, premium, short"),
 "Mid-income regulars": ("Recommendations based on their wine and meat purchases, plus double loyalty points this month", "friendly, practical"),
 "Deal-seeking families": ("Family bundle with 10% off for one week", "friendly, clear about the saving"),
 "Low-spend budget": ("Small welcome-back voucher of 5 MU on the next order", "simple, no pressure"),
}
brief = []
for s_ in NAMES:
    g = d[d.Segment == s_]
    chs = {"web": g.NumWebPurchases.mean(), "store": g.NumStorePurchases.mean(), "catalogue": g.NumCatalogPurchases.mean()}
    cats = {MNT[k]: g[k].mean() for k in MNT}
    brief.append(dict(segment=s_, customers=len(g), selected_for_contact=int(g.Contact.sum()),
                      avg_spend=round(g.Spend.mean()), avg_income=round(g.Income.mean()),
                      last_response_pct=round(g.Response.mean() * 100, 1),
                      avg_children=round(g.Children.mean(), 1), deals_per_customer=round(g.NumDealsPurchases.mean(), 1),
                      main_channel=max(chs, key=chs.get), top_category=max(cats, key=cats.get),
                      second_category=sorted(cats, key=cats.get)[-2], offer=OFFER[s_][0], tone=OFFER[s_][1]))
R["brief"] = brief
R["selected_total"] = int(d.Contact.sum())

# ---------- 5. Outputs ----------
d.to_csv(f"{OUT}/customers_clean_segmented.csv", index=False,
         columns=["ID", "Age", "Education", "Marital_Status", "Income", "IncomeBand", "Children", "Recency", "Spend",
                  "Purchases", "NumWebPurchases", "NumStorePurchases", "NumCatalogPurchases", "NumDealsPurchases",
                  "NumWebVisitsMonth", "PrevAccepted", "Response", "Segment"])
seg_out = prof.reset_index().rename(columns={"Cluster": "Segment"}).rename(columns={"index": "Segment"})
seg_out["response"] = seg_out["response"] * 100; seg_out = seg_out.rename(columns={"response": "response_rate_pct"}); seg_out.round(1).to_csv(f"{OUT}/segment_profiles.csv", index=False)
pd.DataFrame(brief).to_csv(f"{OUT}/campaign_brief.csv", index=False)
d.loc[d.Contact == 1, ["ID", "Segment", "Score"]].sort_values("Score", ascending=False).round(3).to_csv(f"{OUT}/contact_list_top20.csv", index=False)
json.dump(R, open(f"{OUT}/results.json", "w"), indent=1, ensure_ascii=False)
print(json.dumps(R, indent=1, ensure_ascii=False))
