import pandas as pd
import numpy as np

def flags(s):
    return s.astype(str).str.strip().str.lower().map({'yes':1,'true':1,'1':1,'1.0':1,'ya':1,'pass':1,'no':0,'false':0,'0':0,'0.0':0,'tidak':0,'fail':0})

def inspection_rft(r,d):
    x=r.copy(); f=flags(d['First Pass']) if 'First Pass' in d else pd.Series(np.nan,index=d.index)
    a=f.groupby(d.key).agg(['min','max']); conflict=a['min'].ne(a['max']) & a['min'].notna(); a.loc[conflict,'min']=np.nan
    x['RFT Flag']=x.key.map(a['min']); x['RFT Evidence']=np.where(x.key.isin(a.index[conflict]),'Conflicting first pass',np.where(x['RFT Flag'].notna(),'Explicit first pass','Unavailable'))
    return x

def score(x,col):
    a=x.groupby(col,dropna=False)['RFT Flag'].agg(Total='size',Known='count',Passed='sum').reset_index(); a['Failed']=a.Known-a.Passed; a['Unknown']=a.Total-a.Known; a['RFT %']=100*a.Passed/a.Known.replace(0,np.nan); a['Coverage %']=100*a.Known/a.Total; return a

def render(r,d,charts):
    import streamlit as st
    import plotly.express as px
    x=inspection_rft(r,d); n=x['RFT Flag'].count(); p=x['RFT Flag'].sum(); st.header('Right First Time (RFT)'); st.caption('RFT = explicit first-pass successes / inspections with known first-pass evidence. Final acceptance is not RFT. Conflicts are unavailable.')
    for c,(k,v) in zip(st.columns(5),[('RFT',f'{p/n:.2%}' if n else 'N/A'),('First pass',int(p)),('Not first pass',int(n-p)),('Unknown',len(x)-n),('Coverage',f'{n/len(x):.1%}' if len(x) else 'N/A')]):c.metric(k,v)
    target=st.number_input('RFT target (%) - user defined',0.,100.,95.); x['Period']=x['Start Date'].dt.strftime('%Y-%m').fillna('Undated'); tables={'RFT Detail':x,'RFT Overall':score(x.assign(Group='Overall'),'Group')}
    for col in ['Period','Description','Kategori','plant','Vendor No','Batch No']:
        a=score(x,col); a['Target %']=target; a['Gap pp']=a['RFT %']-target; tables['RFT '+col]=a
        with st.expander('RFT by '+col,expanded=col=='Period'):
            st.dataframe(a); charts.plot(px.line(a,x=col,y=['RFT %','Target %'],markers=True,title='RFT by '+col) if col=='Period' else px.bar(a,x=col,y='RFT %',hover_data=['Known','Unknown','Coverage %'],title='RFT by '+col))
    st.dataframe(x[x['RFT Flag'].ne(1)][['key','Description','RFT Flag','RFT Evidence']]); return tables
