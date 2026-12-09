import pandas as pd
import numpy as np

def monthly(r,d):
    x=r.copy(); x['Period']=x['Analysis Period']; x=x[x.Period.notna()].copy()
    x['Accepted']=x.Status.eq('DITERIMA').astype(int); x['Concession']=x.Status.eq('KONSESI').astype(int); x['Rejected']=x.Status.eq('DITOLAK').astype(int)
    x['Testing']=x.key.map(d.groupby('key').size()).fillna(0)
    a=x.groupby(['Period','Production']).agg(Inspection=('key','size'),Testing=('Testing','sum'),Accepted=('Accepted','sum'),Concession=('Concession','sum'),Rejected=('Rejected','sum'),Known=('RFT Flag','count'),Passed=('RFT Flag','sum')).reset_index()
    grid=r.attrs.get('period_grid',[])
    if grid:
        a=a.set_index(['Period','Production']).reindex(pd.MultiIndex.from_product([grid,sorted(r.Production.unique())],names=['Period','Production']),fill_value=0).reset_index()
    a['Total']=a.Inspection; a['Unknown']=a.Total-a.Known; a['Failed']=a.Known-a.Passed
    for label,num,den in [('RFT %','Passed','Known'),('Coverage %','Known','Total'),('Rate %','Concession','Inspection'),('Acceptance %','Accepted','Inspection'),('Rejection %','Rejected','Inspection')]:a[label]=100*a[num]/a[den].replace(0,np.nan)
    return a

def render(r,d,charts):
    import streamlit as st
    import plotly.express as px
    st.header('Production Analytics by Period'); a=monthly(r,d)
    if a.empty:st.info('Tidak ada periode yang dapat diidentifikasi.');return {}
    st.dataframe(a,use_container_width=True)
    metric=st.selectbox('Production metric by period',['RFT %','Rate %','Acceptance %','Rejection %','Inspection','Testing','Coverage %'])
    charts.plot(px.line(a,x='Period',y=metric,color='Production',markers=True,title=f'Period {metric} by Production Name'))
    charts.plot(px.bar(a,x='Period',y='Inspection',color='Production',barmode='group',title='Period Inspection Volume by Production Name'))
    return {'Period Production':a}
