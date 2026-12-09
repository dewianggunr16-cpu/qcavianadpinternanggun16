import pandas as pd
import numpy as np
import streamlit as st
import plotly.express as px
import plotly.graph_objects as go
import sqlite3
from pathlib import Path

def advanced(r,d,limits,charts):
    z=d.copy(); z['Actual']=pd.to_numeric(z.Result.astype(str).str.replace(',','.',regex=False),errors='coerce')
    z[['Min','Max']]=pd.DataFrame([limits(v) for v in z['Ref Spec']],index=z.index,columns=['Min','Max']).astype(float)
    valid=z.Actual.notna() & (z.Min.notna()|z.Max.notna()) & ~(z.Min>z.Max)
    z['OOS']=np.where(valid,((z.Actual<z.Min)|(z.Actual>z.Max)).astype(float),np.nan)
    margin=st.sidebar.slider('Near-limit zone (% tolerance)',0,25,10,key='near_margin')/100
    z['Near']=valid & z.OOS.eq(0) & ((z.Actual-z.Min <= margin*(z.Max-z.Min))|(z.Max-z.Actual <= margin*(z.Max-z.Min)))
    def score(col):
        a=r.groupby(col,dropna=False).Status.agg(Inspection='size',Accepted=lambda s:s.eq('DITERIMA').sum(),Concession=lambda s:s.eq('KONSESI').sum(),Rejected=lambda s:s.eq('DITOLAK').sum()).reset_index(); a['Rate %']=100*a.Concession/a.Inspection; a['Contribution %']=100*a.Concession/max(1,a.Concession.sum()); return a
    tabs=st.tabs(['Risk & Pareto','Plant & Supplier','Statistics','Efficiency & RFT','Early Warning','CAPA','Data Validation & Export'])
    with tabs[0]:
        a=score('Description'); st.dataframe(a); charts.plot(px.scatter(a,x='Contribution %',y='Rate %',size='Inspection',hover_name='Description',title='Product Risk Matrix — Concession Rate vs Contribution'))
        for col in ['Description','keterangan konsesi']:
            p=r[r.Status.eq('KONSESI')][col].fillna('Unknown').value_counts().rename_axis('Item').reset_index(name='Count'); p['Cumulative %']=100*p.Count.cumsum()/max(1,p.Count.sum()); fig=go.Figure(go.Bar(x=p.Item,y=p.Count)); fig.add_scatter(x=p.Item,y=p['Cumulative %'],yaxis='y2',name='Cumulative %'); fig.update_layout(title='Pareto '+col,yaxis2=dict(overlaying='y',side='right',range=[0,100])); charts.plot(fig)
        h=z.pivot_table(index='Description',columns='Param Uji',values='OOS',aggfunc='mean')*100
        if not h.empty: charts.plot(go.Figure(go.Heatmap(z=h.values,x=h.columns,y=h.index,colorscale='RdYlGn_r',zmin=0,zmax=100)).update_layout(title='Product–Parameter OOS Rate Heatmap (%)'))
        st.dataframe(z[z.OOS.eq(1)]); st.caption('OOS rate denominator: numeric tests with readable specifications.')
    with tabs[1]:
        for col in ['plant','Vendor No']:
            if col in r: st.subheader(col); st.dataframe(score(col)); charts.plot(px.bar(score(col),x=col,y='Rate %',hover_data=['Inspection'],title=f'Concession Rate by {col} (%)'))
    with tabs[2]:
        if not z.empty:
            p=st.selectbox('Statistical product',sorted(z.Description.dropna().unique())); x=z[z.Description.eq(p)]; par=st.selectbox('Statistical parameter',sorted(x['Param Uji'].dropna().unique())); x=x[x['Param Uji'].eq(par)].sort_values('Start Date').dropna(subset=['Actual']); v=x.Actual.reset_index(drop=True)
            st.write(v.describe()); charts.plot(px.histogram(x,x='Actual',title=f'{par} Distribution — {p}')); charts.plot(px.box(x,x='plant',y='Actual',title=f'{par} Variation by Plant — {p}'))
            st.subheader(f'{par} Moving Average (5 Tests) — {p}'); charts.line(pd.DataFrame({'Actual':v,'Moving average':v.rolling(5).mean()}),f'{par} Moving Average — {p}'); mr=v.diff().abs(); sigma=mr.mean()/1.128
            if len(v)>=2 and sigma>0:
                st.subheader(f'{par} Individuals Control Chart — {p}'); charts.line(pd.DataFrame({'Actual':v,'CL':v.mean(),'UCL':v.mean()+3*sigma,'LCL':v.mean()-3*sigma}),f'{par} Individuals Control Chart — {p}'); st.subheader(f'{par} Moving Range Control Chart — {p}'); charts.line(pd.DataFrame({'MR':mr,'UCL':3.267*mr.mean(),'CL':mr.mean(),'LCL':0}),f'{par} Moving Range Control Chart — {p}'); st.caption('Exploratory I-MR; verify homogeneous chronological series and stability.')
                if len(v)>=30 and x.Min.notna().all() and x.Max.notna().all() and x.Min.nunique()==1 and x.Max.nunique()==1 and x.Min.iloc[0]<x.Max.iloc[0]:
                    l,u=x.Min.iloc[0],x.Max.iloc[0]; st.write({'Cp exploratory':(u-l)/(6*sigma),'Cpk exploratory':min(u-v.mean(),v.mean()-l)/(3*sigma)}); st.warning('Not a validated capability conclusion; verify stability, distribution and measurement system.')
            q=z[z.Description.eq(p)].pivot_table(index='key',columns='Param Uji',values='Actual',aggfunc='mean'); st.dataframe(q.corr(min_periods=10)); st.caption('Correlation uses inspection means; validate repeated tests and units.')
        m=r.groupby(r['Start Date'].dt.strftime('%Y-%m')).Status.agg(n='size',k=lambda s:s.eq('KONSESI').sum());
        if len(m):
            p=m.k.sum()/m.n.sum(); se=np.sqrt(p*(1-p)/m.n); st.subheader('Monthly Concession Rate P-Chart'); charts.line(pd.DataFrame({'Rate':m.k/m.n,'CL':p,'UCL':(p+3*se).clip(upper=1),'LCL':(p-3*se).clip(lower=0)}),'Monthly Concession Rate P-Chart')
    with tabs[3]:
        if 'Lead Time (Minutes)' in r:
            t=r.copy(); t['Minutes']=pd.to_numeric(t['Lead Time (Minutes)'],errors='coerce'); t=t[t.Minutes.ge(0)]; st.dataframe(t.groupby('Description').Minutes.agg(['count','mean','median','max',lambda s:s.quantile(.9)])); target=st.number_input('Lead time target (minutes, provisional)',min_value=1,value=60); st.write('Above target:',int(t.Minutes.gt(target).sum()))
        for col in ['First Pass','Rework Required','Recheck Required']:
            if col in r:
                v=r[col].astype(str).str.lower().str.strip().map({'yes':1,'no':0,'1':1,'0':0,'true':1,'false':0}); st.write(col, f'{v.mean():.1%}' if v.notna().any() else 'N/A', 'coverage',int(v.notna().sum()))
            else: st.write(col+': N/A — add explicit field')
        n=st.number_input('Rechecks for cost scenario',min_value=0,value=0); mins=st.number_input('Minutes per recheck',min_value=0,value=20); labor=st.number_input('Labor IDR/hour',min_value=0,value=0); mat=st.number_input('Material IDR/recheck',min_value=0,value=0); st.metric('Estimated recheck cost (IDR)',n*(mins/60*labor+mat))
    with tabs[4]:
        st.subheader('Near specification limits'); st.dataframe(z[z.Near]); st.subheader('Repeated concessions'); q=r[r.Status.eq('KONSESI')].groupby(['Description','keterangan konsesi'],dropna=False).size().reset_index(name='Count'); threshold=st.number_input('Repeated concession threshold',min_value=2,value=3); st.dataframe(q[q.Count.ge(threshold)]); st.caption('Review batch history, method, supplier and specification before deciding action. No automatic release.')
    with tabs[5]:
        st.caption('CAPA records are session-only for public deployment. Download before closing the session.')
        with st.form('capa'):
            vals=[st.text_input(k) for k in ['Inspection key','Problem','Root cause','Action','PIC','Due date (YYYY-MM-DD)']]; status=st.selectbox('Status',['Open','In progress','Closed']); verification=st.text_area('Effectiveness verification'); submit=st.form_submit_button('Save CAPA record')
            if submit and vals[1]: st.session_state.setdefault('capa_records',[]).append([*vals,status,verification])
        capa=pd.DataFrame(st.session_state.get('capa_records',[]),columns=['Inspection','Problem','Cause','Action','PIC','Due','Status','Verification']); st.dataframe(capa); st.download_button('Download CAPA CSV',capa.to_csv(index=False).encode('utf-8-sig'),'CAPA.csv')
    with tabs[6]:
        st.write({'Detail rows':len(z),'Numeric spec coverage':int(valid.sum()),'Unassessable tests':int((~valid).sum()),'Duplicate detail rows':int(d.duplicated().sum()),'Unknown status':int((~r.Status.isin(['DITERIMA','KONSESI','DITOLAK'])).sum())}); st.dataframe(z[~valid]); st.download_button('Export enriched test data',z.to_csv(index=False).encode('utf-8-sig'),'qc_analytics.csv')
