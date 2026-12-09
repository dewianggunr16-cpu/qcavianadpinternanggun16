import pandas as pd
import numpy as np

def flags(s):
    return s.astype(str).str.strip().str.lower().map({'yes':1,'true':1,'1':1,'1.0':1,'ya':1,'pass':1,'no':0,'false':0,'0':0,'0.0':0,'tidak':0,'fail':0})

def inspection_rft(r,d,use_frequency=False):
    x=r.copy(); f=flags(d['First Pass']) if 'First Pass' in d else pd.Series(np.nan,index=d.index)
    a=f.groupby(d.key).agg(['min','max']); conflict=a['min'].ne(a['max']) & a['min'].notna(); a.loc[conflict,'min']=np.nan
    x['RFT Flag']=x.key.map(a['min']); x['RFT Evidence']=np.where(x.key.isin(a.index[conflict]),'Conflicting first pass',np.where(x['RFT Flag'].notna(),'Explicit first pass','Unavailable'))
    if use_frequency and 'Frekuensi' in d:
        freq=pd.to_numeric(d.Frekuensi,errors='coerce'); freq=freq.where((freq>=1)&(freq%1==0)); mx=freq.groupby(d.key).max(); complete=freq.notna().groupby(d.key).all()
        v=x.key.map(mx); ok=x.key.map(complete).fillna(False); eligible=x['RFT Evidence'].eq('Unavailable') & ok
        fail=eligible & ((v>1)|((v==1)&x.Status.isin(['KONSESI','DITOLAK'])))
        passed=eligible & v.eq(1)&x.Status.eq('DITERIMA'); x.loc[fail,'RFT Flag']=0; x.loc[passed,'RFT Flag']=1; x.loc[fail|passed,'RFT Evidence']='Frequency + final status proxy'
    return x

def score(x,col):
    a=x.groupby(col,dropna=False)['RFT Flag'].agg(Total='size',Known='count',Passed='sum').reset_index(); a['Failed']=a.Known-a.Passed; a['Unknown']=a.Total-a.Known; a['RFT %']=100*a.Passed/a.Known.replace(0,np.nan); a['Coverage %']=100*a.Known/a.Total; return a

def fill_periods(a,grid):
    if not grid:return a
    a=a.set_index('Period').reindex(grid).rename_axis('Period').reset_index()
    for c in ['Total','Known','Passed','Failed','Unknown']:a[c]=a[c].fillna(0)
    return a

def pchart(x):
    a=score(x[x.Period.ne('Undated')],'Period'); a=fill_periods(a,x.attrs.get('period_grid',[])); n=a.Known.sum(); p=a.Passed.sum()/n if n else np.nan; se=np.sqrt(p*(1-p)/a.Known.replace(0,np.nan)); a['CL']=100*p; a['UCL']=100*(p+3*se).clip(upper=1); a['LCL']=100*(p-3*se).clip(lower=0); a['Signal']=np.where(a.Known.eq(0),'Unavailable',np.where((a['RFT %']>a.UCL)|(a['RFT %']<a.LCL),'Outside limits','Within limits')); return a

def reason_table(x,d):
    q=d[d.key.isin(x.loc[x['RFT Flag'].eq(0),'key'])].copy(); reason=q['Non-RFT Reason'].where(q['Non-RFT Reason'].ne('Tidak tercatat'),q['keterangan konsesi']); q['Reason']=reason.fillna('Tidak tercatat'); q=q[['key','Reason']].drop_duplicates(); known=q[q.Reason.ne('Tidak tercatat')]; q=q[~(q.Reason.eq('Tidak tercatat')&q.key.isin(known.key))]; a=q.Reason.value_counts().rename_axis('Reason').reset_index(name='Frequency'); a['Cumulative %']=100*a.Frequency.cumsum()/a.Frequency.sum(); return a

def render(r,d,charts,use_frequency=False):
    import streamlit as st
    import plotly.express as px
    import plotly.graph_objects as go
    from plotly.subplots import make_subplots
    x=inspection_rft(r,d,use_frequency); n=x['RFT Flag'].count(); p=x['RFT Flag'].sum(); st.header('Right First Time (RFT)'); st.caption('Known first pass denominator. Frequency proxy only if confirmed: max cycle = 1 and accepted; repeated cycles or concession/rejection = non-RFT. Unknown excluded. Inspection-level, not batch-level yield.')
    for c,(k,v) in zip(st.columns(6),[('RFT',f'{p/n:.2%}' if n else 'N/A'),('First pass',int(p)),('Not first pass',int(n-p)),('Unknown',len(x)-n),('Coverage',f'{n/len(x):.1%}' if len(x) else 'N/A'),('Parameter rows',len(d))]):c.metric(k,v)
    target=st.number_input('RFT target (%) - user defined',0.,100.,95.); x['Period']=x['Analysis Period'].fillna('Undated'); tables={'RFT Detail':x,'RFT Overall':score(x.assign(Group='Overall'),'Group')}
    donut=pd.DataFrame({'Outcome':['RFT','Non-RFT','Unknown'],'Count':[p,n-p,len(x)-n]});tables['RFT Donut']=donut; charts.plot(px.pie(donut,names='Outcome',values='Count',hole=.6,title='Overall RFT - Inspection outcomes'))
    a=pchart(x);tables['RFT P Chart']=a
    if a.Known.sum():charts.plot(px.line(a,x='Period',y=['RFT %','UCL','CL','LCL'],markers=True,title='RFT P-Chart - Selected period proportion'));st.caption('Variable period sample sizes; exploratory Phase I limits. Check independence and stable baseline.')
    else:st.info('P-Chart unavailable: no dated known first-pass observations.')
    a=reason_table(x,d);tables['Non RFT Pareto']=a
    if len(a):
        fig=make_subplots(specs=[[{'secondary_y':True}]]);fig.add_bar(x=a.Reason,y=a.Frequency,name='Frequency');fig.add_scatter(x=a.Reason,y=a['Cumulative %'],name='Cumulative %',secondary_y=True);fig.update_yaxes(range=[0,105],secondary_y=True);fig.update_layout(title='Non-RFT Reason - Pareto');charts.plot(fig)
    st.caption('Reasons are recorded labels, counted once per inspection and reason; multiple reasons may exceed failed inspections. Missing reasons remain unknown.')
    for col in ['Period','Production','Description','Kategori','plant','Vendor No','Batch No']:
        if col=='Production' and x[col].eq('Tidak tercatat').all():st.info('RFT by Production unavailable: map production column.');continue
        a=score(x,col); a=fill_periods(a,x.attrs.get('period_grid',[])) if col=='Period' else a; a['Target %']=target; a['Gap pp']=a['RFT %']-target; tables['RFT '+col]=a
        with st.expander('RFT by '+col,expanded=col in ['Period','Production']):
            st.dataframe(a); charts.plot(px.line(a,x=col,y=['RFT %','Target %'],markers=True,title='RFT by '+col) if col=='Period' else px.bar(a,x=col,y='RFT %',hover_data=['Known','Unknown','Coverage %'],title='RFT by '+col))
    st.dataframe(x[x['RFT Flag'].ne(1)][['key','Description','RFT Flag','RFT Evidence']]); return tables
