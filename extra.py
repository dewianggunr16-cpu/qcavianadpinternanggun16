import pandas as pd
import numpy as np

def render_extra(r,d,limits,charts):
    import streamlit as st
    import plotly.express as px
    from scipy import stats
    tables={}; st.header('Quality Performance & Statistical Workbench')
    tabs=st.tabs(['Scorecards','Period trends','Specification','Statistical tests','Custom chart'])
    with tabs[0]:
        for col in ['Description','Kategori','plant','Production','Vendor No','Batch No']:
            a=r.assign(Accepted=r.Status.eq('DITERIMA').astype(int),Concession=r.Status.eq('KONSESI').astype(int),Rejected=r.Status.eq('DITOLAK').astype(int)).groupby(col).agg(Inspection=('key','size'),Accepted=('Accepted','sum'),Concession=('Concession','sum'),Rejected=('Rejected','sum')).reset_index(); a['Testing']=a[col].map(d.assign(Kategori=d.key.map(r.set_index('key').Kategori)).groupby(col).size()).fillna(0); a['Rate %']=100*a.Concession/a.Inspection; a['Contribution %']=100*a.Concession/a.Concession.sum() if a.Concession.sum() else np.nan; tables['Quality '+col]=a
            with st.expander('Performance by '+col):st.dataframe(a);charts.plot(px.bar(a,x=col,y=['Accepted','Concession','Rejected'],title='Quality performance by '+col,barmode='stack'))
        a=tables['Quality Description']; st.write('Largest concession count:',a.loc[a.Concession.idxmax(),'Description'] if a.Concession.sum() else 'No concessions recorded')
    with tabs[1]:
        a=r.assign(Period=r['Analysis Period']).groupby('Period').Status.value_counts().unstack(fill_value=0).reindex(columns=['DITERIMA','KONSESI','DITOLAK','UNKNOWN'],fill_value=0); a=a.reindex(r.attrs.get('period_grid',a.index),fill_value=0); a['Inspection']=r.groupby(r['Analysis Period']).size().reindex(a.index,fill_value=0); a['Testing']=d.groupby(d['Analysis Period']).size().reindex(a.index,fill_value=0); a['Rate %']=100*a.KONSESI/a.Inspection.replace(0,np.nan); a['Acceptance %']=100*a.DITERIMA/a.Inspection.replace(0,np.nan); a['Rejection %']=100*a.DITOLAK/a.Inspection.replace(0,np.nan); a=a.reset_index();tables['Period Quality']=a;charts.plot(px.line(a,x='Period',y=['Inspection','Testing'],title='Inspection and testing volume'));charts.plot(px.line(a,x='Period',y=['Rate %','Acceptance %','Rejection %'],title='Quality rates by period'))
        q=r[r.Status.eq('KONSESI')].assign(Period=lambda x:x['Analysis Period']); a=q.groupby(['Period','keterangan konsesi']).size().reset_index(name='Count');tables['Reason Trend']=a;charts.plot(px.bar(a,x='Period',y='Count',color='keterangan konsesi',title='Concession reason trend'))
    with tabs[2]:
        z=d[['key','Description','Param Uji','Result','Ref Spec']].copy();z['Actual']=pd.to_numeric(z.Result.astype(str).str.replace(',','.',regex=False),errors='coerce');z[['LSL','USL']]=pd.DataFrame([limits(v) for v in z['Ref Spec']],index=z.index,columns=[0,1]).astype(float); valid=z.Actual.notna()&(z.LSL.notna()|z.USL.notna());z['Deviation']=np.maximum((z.LSL-z.Actual).fillna(0).clip(lower=0),(z.Actual-z.USL).fillna(0).clip(lower=0)).where(valid);z['OOS']=z.Deviation.gt(0).astype(float).where(valid);tables['Compliance Detail']=z; a=z.groupby('Param Uji').OOS.agg(Assessed='count',Failures='sum').reset_index();a['Compliance %']=100*(1-a.Failures/a.Assessed.replace(0,np.nan));tables['Parameter Failure']=a;st.dataframe(a);charts.plot(px.bar(a,x='Param Uji',y='Failures',title='Parameter failure count'))
    with tabs[3]:
        p=st.selectbox('Workbench product',sorted(d.Description.unique()));q=d[d.Description.eq(p)];par=st.selectbox('Workbench parameter',sorted(q['Param Uji'].unique()));q=q[q['Param Uji'].eq(par)].copy();q['Actual']=pd.to_numeric(q.Result.astype(str).str.replace(',','.',regex=False),errors='coerce');q=q.dropna(subset=['Actual']).sort_values('Start Date');v=q.Actual; a=pd.DataFrame({'Statistic':['Count','Mean','Median','SD','Min','Max'],'Value':[len(v),v.mean(),v.median(),v.std(),v.min(),v.max()]});tables['Selected Statistics']=a;st.dataframe(a)
        results=[]
        if 3<=len(v)<=5000 and v.nunique()>1:
            t,pv=stats.shapiro(v);results.append(['Shapiro-Wilk',t,pv]); (theory,actual),_=stats.probplot(v); a=pd.DataFrame({'Theoretical':theory,'Actual':actual});tables['QQ Plot']=a;charts.plot(px.scatter(a,x='Theoretical',y='Actual',title='Normal probability plot'))
        if len(v)>=2 and v.std()>0:
            mu=st.number_input('Hypothesized mean',value=float(v.mean()));t,pv=stats.ttest_1samp(v,mu);results.append(['One sample t-test',t,pv]);groups=[g.Actual.values for _,g in q.groupby('plant') if len(g)>=2];
            if len(groups)>=2 and any(np.std(g)>0 for g in groups):
                t,pv=stats.f_oneway(*groups);results.append(['One-way ANOVA by plant',t,pv])
                if len(groups)==2:t,pv=stats.ttest_ind(*groups,equal_var=False);results.append(['Welch t-test by plant',t,pv])
            bounds=pd.DataFrame([limits(x) for x in q['Ref Spec']],columns=['LSL','USL']);
            if len(v)>=30 and bounds.notna().all().all() and bounds.nunique().eq(1).all():
                l,u=bounds.iloc[0];sd=v.std();within=v.diff().abs().mean()/1.128
                if u>l and within>0:
                    a=pd.DataFrame({'Metric':['Cp','Cpk','Pp','Ppk'],'Value':[(u-l)/(6*within),min(u-v.mean(),v.mean()-l)/(3*within),(u-l)/(6*sd),min(u-v.mean(),v.mean()-l)/(3*sd)]});tables['Capability']=a;st.dataframe(a);st.warning('Exploratory: confirm stability, normality and measurement system.')
        a=pd.DataFrame(results,columns=['Test','Statistic','p-value']);tables['Statistical Tests']=a;st.dataframe(a);st.caption('Check independence and distribution assumptions; p-values do not prove practical significance.')
        wide=d[d.Description.eq(p)].assign(Actual=lambda x:pd.to_numeric(x.Result,errors='coerce')).pivot_table(index='key',columns='Param Uji',values='Actual');
        if wide.shape[1]>=2:
            x=st.selectbox('Regression X',list(wide));y=st.selectbox('Regression Y',list(wide),index=1);a=wide[[x,y]].dropna() if x!=y else pd.DataFrame();
            if len(a)>=3 and a[x].nunique()>1 and a[y].nunique()>1:
                fit=stats.linregress(a[x],a[y]);a=a.assign(Fitted=fit.intercept+fit.slope*a[x]);tables['Regression Data']=a;tables['Regression Summary']=pd.DataFrame({'Metric':['Slope','Intercept','R squared','p-value'],'Value':[fit.slope,fit.intercept,fit.rvalue**2,fit.pvalue]});st.dataframe(tables['Regression Summary']);charts.plot(px.scatter(a,x=x,y=y,title='Regression scatter'));st.caption('Association is not causation.')
    with tabs[4]:
        a=tables['Quality Description'];kind=st.selectbox('Chart type',['Bar','Grouped bar','100% stacked','Doughnut','Bubble','Radar','Waterfall']);
        if kind=='Doughnut':fig=px.pie(a,names='Description',values='Inspection',hole=.5,title='Inspection distribution')
        elif kind=='Bubble':fig=px.scatter(a,x='Contribution %',y='Rate %',size='Inspection',hover_name='Description',title='Product risk bubble')
        elif kind=='Radar':fig=px.line_polar(a,r='Rate %',theta='Description',line_close=True,title='Concession rate radar')
        elif kind=='Waterfall':
            import plotly.graph_objects as go
            fig=go.Figure(go.Waterfall(x=a.Description,y=a.Concession)).update_layout(title='Cumulative concession count')
        else:
            b=a.copy(); cols=['Accepted','Concession','Rejected'];
            if kind=='100% stacked':b[cols]=b[cols].div(b.Inspection,axis=0)*100
            fig=px.bar(b,x='Description',y=cols,barmode='group' if kind=='Grouped bar' else 'stack',title=kind+' quality performance')
        charts.plot(fig)
    return tables
