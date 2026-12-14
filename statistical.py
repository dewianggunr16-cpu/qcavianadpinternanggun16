import pandas as pd
import numpy as np
from scipy import stats
import plotly.express as px
import streamlit as st

def render_statistics(d,limits,charts):
    st.caption('Statistical methods implemented in Python; not connected to licensed Minitab.')
    p=st.selectbox('Product',sorted(d.Description.unique())); q=d[d.Description.eq(p)]
    par=st.selectbox('Parameter',sorted(q['Param Uji'].unique())); q=q[q['Param Uji'].eq(par)].copy().sort_values('Start Date')
    q['Actual']=pd.to_numeric(q.Result.astype(str).str.replace(',','.',regex=False),errors='coerce');q=q.dropna(subset=['Actual']);v=q.Actual.reset_index(drop=True); out={}
    if len(v)<2: st.warning('Insufficient numeric observations');return out
    a=v.describe().rename('Value').reset_index();out['Descriptive Statistics']=a;st.dataframe(a)
    charts.plot(px.histogram(q,x='Actual',title='Histogram — '+par));charts.plot(px.box(q,y='Actual',title='Boxplot — '+par))
    mr=v.diff().abs(); sigma=mr.mean()/1.128
    a=pd.DataFrame({'Sequence':range(1,len(v)+1),'Actual':v,'CL':v.mean(),'UCL':v.mean()+3*sigma,'LCL':v.mean()-3*sigma,'MR':mr,'MR CL':mr.mean(),'MR UCL':3.267*mr.mean(),'MR LCL':0});out['I MR']=a
    charts.plot(px.line(a,x='Sequence',y=['Actual','CL','UCL','LCL'],title='Individuals control chart'));charts.plot(px.line(a,x='Sequence',y=['MR','MR CL','MR UCL','MR LCL'],title='Moving range control chart'))
    (x,y),_=stats.probplot(v);a=pd.DataFrame({'Theoretical':x,'Actual':y});out['Probability Plot']=a;charts.plot(px.scatter(a,x='Theoretical',y='Actual',title='Normal probability plot'))
    tests=[]
    if 3<=len(v)<=5000 and v.nunique()>1:
        t,pv=stats.shapiro(v);tests.append(['Shapiro-Wilk',t,pv])
    if v.std()>0:
        mu=st.number_input('Hypothesized mean',value=float(v.mean()));t,pv=stats.ttest_1samp(v,mu);tests.append(['One sample t-test',t,pv])
    groups=[g.Actual.values for _,g in q.groupby('plant') if len(g)>=2]
    if len(groups)>=2 and any(np.std(g)>0 for g in groups):
        t,pv=stats.f_oneway(*groups);tests.append(['ANOVA by plant',t,pv])
    out['Statistical Tests']=pd.DataFrame(tests,columns=['Method','Statistic','p-value']);st.dataframe(out['Statistical Tests'])
    b=pd.DataFrame([limits(s) for s in q['Ref Spec']]);
    if len(v)>=30 and b.notna().all().all() and b.nunique().eq(1).all() and sigma>0 and v.std()>0:
        l,u=b.iloc[0];out['Capability']=pd.DataFrame({'Metric':['Cp','Cpk','Pp','Ppk'],'Value':[(u-l)/(6*sigma),min(u-v.mean(),v.mean()-l)/(3*sigma),(u-l)/(6*v.std()),min(u-v.mean(),v.mean()-l)/(3*v.std())]});st.dataframe(out['Capability'])
    st.warning('Exploratory results: verify chronological order, independence, stability, distribution and measurement system before decisions.')
    return out
