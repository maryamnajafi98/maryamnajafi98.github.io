"""UCI Online Retail II: full transaction-level analytics, RFM, cohort retention.
Usage: python retail_analysis.py online_retail_II.xlsx --out results
Source: https://archive.ics.uci.edu/dataset/502/online+retail+ii
Dependencies: pandas, openpyxl, matplotlib. Download the original workbook first.
"""
import argparse
from pathlib import Path
import pandas as pd
import matplotlib.pyplot as plt

def run(path, out):
    out=Path(out); out.mkdir(parents=True,exist_ok=True)
    frames=pd.read_excel(path,sheet_name=None)
    d=pd.concat(frames.values(),ignore_index=True)
    d.columns=d.columns.str.strip().str.lower().str.replace(' ','_',regex=False)
    d=d.rename(columns={'invoice':'invoice_no','price':'unit_price','customer_id':'customer_id','invoicedate':'invoice_date','stockcode':'stock_code','customerid':'customer_id','invoiceno':'invoice_no','unitprice':'unit_price'})
    required=['invoice_no','stock_code','invoice_date','quantity','unit_price','customer_id','country']
    assert set(required)<=set(d.columns),d.columns.tolist()
    n=len(d); d['invoice_date']=pd.to_datetime(d.invoice_date,errors='coerce'); d['quantity']=pd.to_numeric(d.quantity,errors='coerce'); d['unit_price']=pd.to_numeric(d.unit_price,errors='coerce')
    d=d.dropna(subset=['invoice_no','invoice_date','quantity','unit_price']); d=d[d.unit_price>0].copy()
    d['amount']=d.quantity*d.unit_price; d['is_return']=d.invoice_no.astype(str).str.upper().str.startswith('C') | (d.quantity<0)
    d['month']=d.invoice_date.dt.to_period('M').astype(str)
    d['gross_sales']=d.amount.where(~d.is_return & (d.quantity>0),0); d['return_value']=d.amount.abs().where(d.is_return,0)
    d['net_sales']=d.gross_sales-d.return_value
    monthly=d.groupby('month').agg(gross_sales=('gross_sales','sum'),returns=('return_value','sum'),net_sales=('net_sales','sum'))
    monthly['return_rate']=monthly.returns/monthly.gross_sales.replace(0,float('nan')); monthly.to_csv(out/'monthly_sales.csv')
    d.groupby('country').agg(net_sales=('net_sales','sum'),gross_sales=('gross_sales','sum'),returns=('return_value','sum')).sort_values('net_sales',ascending=False).to_csv(out/'country_sales.csv')
    d.groupby('stock_code').agg(net_sales=('net_sales','sum'),returns=('return_value','sum')).sort_values('net_sales',ascending=False).to_csv(out/'product_sales.csv')
    sales=d[(~d.is_return)&(d.quantity>0)&d.customer_id.notna()].copy(); snap=d.invoice_date.max()+pd.Timedelta(days=1)
    r=sales.groupby('customer_id').agg(last_purchase=('invoice_date','max'),frequency=('invoice_no','nunique'),monetary=('gross_sales','sum'))
    r['recency']=(snap-r.last_purchase).dt.days
    for col,ascending in [('recency',False),('frequency',True),('monetary',True)]:
        r[col+'_score']=pd.cut(r[col].rank(pct=True,ascending=ascending),[0,.2,.4,.6,.8,1],labels=[1,2,3,4,5],include_lowest=True).astype(int)
    r['segment']='Develop'; r.loc[(r.recency_score<=2)&(r.monetary_score>=4),'segment']='Win back'; r.loc[(r.recency_score>=4)&(r.frequency_score>=4),'segment']='Champions'; r.loc[(r.recency_score>=4)&(r.frequency_score<=2),'segment']='New or recent'
    r.groupby('segment').agg(customers=('frequency','size'),gross_sales=('monetary','sum'),median_recency=('recency','median')).to_csv(out/'segments.csv')
    sales['period']=sales.invoice_date.dt.to_period('M'); sales['cohort']=sales.groupby('customer_id').period.transform('min'); sales['age']=(sales.period.astype('int64')-sales.cohort.astype('int64'))
    counts=sales.groupby(['cohort','age']).customer_id.nunique().unstack(); retention=counts.div(counts[0],axis=0); retention.to_csv(out/'cohort_retention.csv')
    # First observed purchase is not necessarily true acquisition; incomplete final month.
    ax=monthly[['gross_sales','net_sales']].plot(figsize=(10,4)); ax.set_ylabel('GBP'); ax.set_title('Monthly sales (first/last periods may be partial)'); plt.tight_layout(); plt.savefig(out/'monthly_sales.png',dpi=150); plt.close()
    pd.DataFrame([{'raw_rows':n,'usable_rows':len(d),'known_customer_purchase_rows':len(sales),'customer_count':len(r),'first_date':str(d.invoice_date.min()),'last_date':str(d.invoice_date.max()),'missing_customer_rows':int(d.customer_id.isna().sum())}]).to_csv(out/'quality_checks.csv',index=False)
    # No customer identifiers exported to public portfolio. Keep source workbook private/local.
    print('Saved aggregate outputs to',out)
if __name__=='__main__':
    p=argparse.ArgumentParser(); p.add_argument('workbook'); p.add_argument('--out',default='results'); a=p.parse_args(); run(a.workbook,a.out)
