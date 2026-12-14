import pandas as pd
import numpy as np
from rft_engine import classify
from rft import score,pchart,fill_periods

def render(r,d,charts,use_frequency=False):
    import streamlit as st
    import plotly.express as px
    st.header('Advanced RFT Analytics')
    level=st.radio('RFT method',['Batch','Inspection','Parameter'],horizontal=True)
    required={}
    if level=='Batch':
        st.caption('Confirm mandatory parameters per item. Without confirmation a passing batch is Data Insufficient.')
        with st.expander('Mandatory parameter master'):
            for item,g in d.groupby('Kode Item'):
                opts=sorted(g['Param Uji'].dropna().astype(str).unique()); required[str(item)]=set(st.multiselect(str(item),opts,key='mandatory_'+str(item)))
    x,report=classify(d,level,use_frequency,required); x.attrs['period_grid']=r.attrs.get('period_grid',[]); x['Period']=x.Period.fillna('Undated'); n=x['RFT Flag'].count(); p=x['RFT Flag'].sum()
    for c,(k,v) in zip(st.columns(5),[('Unique units',len(x)),('RFT',f'{p/n:.2%}' if n else 'N/A'),('Non-RFT',int(n-p)),('Data Insufficient',len(x)-n),('Coverage',f'{n/len(x):.1%}' if len(x) else 'N/A')]):c.metric(k,v)
    st.dataframe(report); st.caption('Missing identifiers excluded from unit counts and reported above. Period uses first available row in selected scope; results are not lifetime batch history.')
    donut=pd.DataFrame({'Outcome':['RFT','Non-RFT','Data Insufficient'],'Count':[p,n-p,len(x)-n]}); charts.plot(px.pie(donut,names='Outcome',values='Count',hole=.6,title=level+' RFT'))
    tables={'RFT Detail':x,'RFT Data Quality':report,'RFT Donut':donut,'RFT Overall':score(x.assign(Group='Overall'),'Group')}
    if len(x):
        a=pchart(x);tables['RFT P Chart']=a
        if a.Known.sum():charts.plot(px.line(a,x='Period',y=['RFT %','CL','UCL','LCL'],markers=True,title=level+' RFT P-Chart'))
        for col in ['Period','Production','plant','Description','Kode Item','Param Uji']:
            if col not in x:continue
            a=score(x,col);a=fill_periods(a,x.attrs['period_grid']) if col=='Period' else a;tables['RFT '+col]=a
            with st.expander('RFT by '+col,expanded=col in ['Period','Production']):
                st.dataframe(a);charts.plot(px.line(a,x=col,y='RFT %',markers=True) if col=='Period' else px.bar(a,x=col,y='RFT %'))
        a=x.loc[x['RFT Flag'].eq(0),'RFT Evidence'].str.split(' | ',regex=False).explode().value_counts().rename_axis('Reason').reset_index(name='Frequency');a['Cumulative %']=100*a.Frequency.cumsum()/a.Frequency.sum();tables['Non RFT Pareto']=a
        if len(a):charts.plot(px.bar(a,x='Reason',y='Frequency',title='Non-RFT failure reasons'))
    st.dataframe(x);return tables
