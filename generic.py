import streamlit as st, pandas as pd, plotly.express as px
from excel_export import Export
from chart_download import Charts
from formulas import enrich

def generic(d):
    st.subheader('Analisis data umum');st.dataframe(d);st.write({'Rows':len(d),'Columns':len(d.columns),'Missing cells':int(d.isna().sum().sum())});e=Export();e.table('Raw Data',d);charts=Charts();numeric=list(d.select_dtypes(include='number').columns)
    if numeric:
        c=st.selectbox('Kolom numerik',numeric);v=d[c].reset_index(drop=True);a=pd.DataFrame({'Sequence':v.index+1,'Actual':v});charts.plot(px.line(a,x='Sequence',y='Actual',title=f'{c} Trend'));charts.plot(px.histogram(a,x='Actual',title=f'{c} Distribution'));e.chart('Selected Trend',a,f'{c} Trend');e.table('Statistics',d[numeric].describe().reset_index());s=e.w.create_sheet('Formula Statistics');s.append(['Column','Count','Average','Min','Max','Std Dev']);from openpyxl.utils import get_column_letter
        for col in numeric:
            l=get_column_letter(list(d.columns).index(col)+1);ref=f"'Raw Data'!{l}2:{l}{len(d)+1}";s.append([str(col),f'=COUNT({ref})',f'=IFERROR(AVERAGE({ref}),"")',f'=IF(COUNT({ref}),MIN({ref}),"")',f'=IF(COUNT({ref}),MAX({ref}),"")',f'=IFERROR(STDEV({ref}),"")'])
    c=st.selectbox('Kolom frekuensi',list(d.columns));a=d[c].astype(str).value_counts().head(50).rename_axis('Value').reset_index(name='Count');charts.plot(px.bar(a,x='Value',y='Count',title=f'{c} Frequency'));e.chart('Frequency',a,f'{c} Frequency','bar');
    from pro import workspace,append_report
    tables=workspace(d,charts);b=append_report(enrich(e.bytes(),charts),d,d,tables,{});st.download_button('Download Excel',b,'Data_Analytics.xlsx');st.download_button('Download semua',charts.archive(b),'Data_Analytics.zip')
