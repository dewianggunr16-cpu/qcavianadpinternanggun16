import numpy as np
import pandas as pd
from scipy import stats
import plotly.express as px
from openpyxl.utils import get_column_letter

def analyze(frame, col, group=None, other=None, alpha=.05, window=5):
    v=pd.to_numeric(frame[col],errors='coerce').dropna().reset_index(drop=True)
    tables={}; figures=[]
    if len(v)<2:return tables,figures
    a=pd.DataFrame({'Sequence':np.arange(1,len(v)+1),'Actual':v,'Moving average':v.rolling(window).mean(),'EMA':v.ewm(span=window,adjust=False).mean(),'Rolling SD':v.rolling(window).std()});tables['Pro Trend']=a
    figures.append(px.line(a,x='Sequence',y=['Actual','Moving average','EMA'],title=f'{col} — Trend and smoothing'))
    figures.append(px.histogram(v,x=v,title=f'{col} — Histogram'))
    figures.append(px.box(v,y=v,title=f'{col} — Boxplot'))
    q=stats.probplot(v,dist='norm')[0]; qq=pd.DataFrame({'Theoretical':q[0],'Observed':q[1]});tables['Pro QQ']=qq;figures.append(px.scatter(qq,x='Theoretical',y='Observed',title=f'{col} — Normal probability plot'))
    rows=[]
    def test(name,res):rows.append([name,float(res.statistic),float(res.pvalue),'Reject H0' if res.pvalue<alpha else 'Do not reject H0'])
    if 3<=len(v)<=5000 and v.nunique()>1:test('Shapiro-Wilk (normality)',stats.shapiro(v))
    if group and group!=col:
        g=frame[[group,col]].copy();g[col]=pd.to_numeric(g[col],errors='coerce');g=g.dropna(); groups=[x[col].values for _,x in g.groupby(group) if len(x)>=2]
        if 2<=len(groups)<=30:
            test('Kruskal-Wallis (distribution)',stats.kruskal(*groups)) if g[col].nunique()>1 else None
            if len(groups)==2:test('Welch t (means)',stats.ttest_ind(*groups,equal_var=False))
            test('One-way ANOVA (means)',stats.f_oneway(*groups));test('Levene (variance)',stats.levene(*groups));figures.append(px.box(g,x=group,y=col,title=f'{col} — Comparison by {group}'))
    if other and other!=col:
        p=frame[[other,col]].apply(pd.to_numeric,errors='coerce').dropna()
        if len(p)>=3 and p.nunique().min()>1:
            fit=stats.linregress(p[other],p[col]);p['Fitted']=fit.intercept+fit.slope*p[other];p['Residual']=p[col]-p.Fitted;tables['Pro Regression']=p;tables['Pro Model']=pd.DataFrame({'Metric':['Slope','Intercept','R squared','p value'],'Value':[fit.slope,fit.intercept,fit.rvalue**2,fit.pvalue]});test('Pearson correlation',stats.pearsonr(p[other],p[col]));test('Spearman correlation',stats.spearmanr(p[other],p[col]));figures.append(px.scatter(p,x=other,y=col,title=f'{col} vs {other} — Regression',trendline='ols'));figures.append(px.scatter(p,x='Fitted',y='Residual',title='Regression residuals'))
    tables['Pro Tests']=pd.DataFrame(rows,columns=['Method','Statistic','p value','Decision'])
    return tables,figures

def workspace(frame,charts):
    import streamlit as st
    st.header('Statistical laboratory')
    numeric=[c for c in frame if pd.to_numeric(frame[c],errors='coerce').notna().sum()>=3 and not pd.api.types.is_datetime64_any_dtype(frame[c])]
    if not numeric:return {}
    col=st.selectbox('Response variable',numeric,key='pro_response');group=st.selectbox('Comparison group',[None]+[c for c in frame if c!=col and 2<=frame[c].nunique()<=30],key='pro_group');other=st.selectbox('Predictor',[None]+[c for c in numeric if c!=col],key='pro_predictor');alpha=st.selectbox('Significance level',[.05,.01,.1],key='pro_alpha');window=st.number_input('Smoothing window',2,100,5,key='pro_window')
    st.caption('Exploratory: verify independence, sampling design, normality and equal variances where required. Correlation does not imply causation. No multiple-testing adjustment.')
    tables,figures=analyze(frame,col,group,other,alpha,window)
    for name,t in tables.items():st.subheader(name);st.dataframe(t)
    for f in figures:charts.plot(f)
    return tables

def append_report(data,raw,clean,tables,mapping):
    import io
    from openpyxl import load_workbook
    from excel_export import Export
    e=Export();e.w=load_workbook(io.BytesIO(data));e.table('Original Input',raw);s=e.table('Analysis Input',clean);e.table('Column Mapping',pd.DataFrame(list(mapping.items()),columns=['Role','Source']));e.table('Data Profile',pd.DataFrame({'Column':raw.columns,'Missing':raw.isna().sum().values,'Unique':raw.nunique().values,'Type':raw.dtypes.astype(str).values}));
    t=e.w.create_sheet('Live Statistics');t.append(['Column','Count','Mean','Median','Min','Max','SD','Variance','Q1','Q3','Skew','Kurtosis']);
    for j,c in enumerate(clean.columns,1):
        if not pd.api.types.is_numeric_dtype(clean[c]):continue
        ref=f"'Analysis Input'!{get_column_letter(j)}2:{get_column_letter(j)}{len(clean)+1}";t.append([str(c)]+[f'=IFERROR({fn}({ref}{extra}),"")' for fn,extra in [('COUNT',''),('AVERAGE',''),('MEDIAN',''),('MIN',''),('MAX',''),('STDEV',''),('VAR',''),('QUARTILE',',1'),('QUARTILE',',3'),('SKEW',''),('KURT','')]])
    for name,d in tables.items():
        if name=='Pro Trend':
            e.chart(name,d,'Selected response trend');s=e.w[name];
            for i in range(2,s.max_row+1):s.cell(i,1,f'=ROW()-1')
        elif name=='Pro QQ':e.chart(name,d,'Normal probability plot','scatter')
        else:e.table(name,d)
    e.table('Method Notes',pd.DataFrame([['Live Statistics','Excel formulas on Analysis Input; fixed row range'],['Pro Tests','SciPy snapshots; rerun app after changing data'],['Pro Trend','Rolling mean, EMA and SD computed in Python'],['Regression','OLS via scipy.linregress; observational association only']],columns=['Module','Method']))
    return e.bytes()
