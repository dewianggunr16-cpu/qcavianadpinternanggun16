import io, re, math
import pandas as pd
from openpyxl import Workbook
from openpyxl.styles import Font, PatternFill
from openpyxl.utils import get_column_letter
from openpyxl.chart import LineChart, BarChart, ScatterChart, Reference, Series

class Export:
    def __init__(self):
        self.w=Workbook(); self.w.remove(self.w.active)
    def table(self,name,data):
        name=re.sub(r'[\\/*?:\[\]]','_',name)[:31]; base=name; i=2
        while name in self.w.sheetnames: name=base[:27]+str(i); i+=1
        s=self.w.create_sheet(name); d=pd.DataFrame(data)
        def val(v):
            if pd.isna(v): return None
            if hasattr(v,'item') and not isinstance(v,str): v=v.item()
            if isinstance(v,pd.Timestamp): v=v.to_pydatetime()
            if isinstance(v,float) and not math.isfinite(v): return None
            return v
        for row in [list(map(str,d.columns))]: s.append(row)
        for row in d.itertuples(index=False,name=None):
            s.append([val(v) for v in row]);
            for c in s[s._current_row]:
                if isinstance(c.value,str): c.data_type='s'
        for c in s[1]: c.font=Font(bold=True,color='FFFFFF'); c.fill=PatternFill('solid',fgColor='17695E')
        s.freeze_panes='B2'; s.auto_filter.ref=s.dimensions
        for j,col in enumerate(d.columns,1): s.column_dimensions[get_column_letter(j)].width=min(45,max(14,len(str(col))+3))
        return s
    def chart(self,name,data,title,kind='line',x_title='',y_title=''):
        s=self.table(name,data)
        if s.max_row<2 or s.max_column<2:return
        if kind=='scatter':
            c=ScatterChart(); c.series.append(Series(Reference(s,min_col=2,min_row=2,max_row=s.max_row),Reference(s,min_col=1,min_row=2,max_row=s.max_row),title_from_data=False,title='Rate %'))
        else:
            c=BarChart() if kind in ('bar','stack') else LineChart()
            if kind=='stack': c.grouping='stacked'; c.overlap=100
            c.add_data(Reference(s,min_col=2,max_col=s.max_column,min_row=1,max_row=s.max_row),titles_from_data=True); c.set_categories(Reference(s,min_col=1,min_row=2,max_row=s.max_row))
        c.title=title;c.x_axis.title=x_title;c.y_axis.title=y_title;c.width=25;c.height=13;s.add_chart(c,get_column_letter(s.max_column+2)+'2')
    def bytes(self):
        b=io.BytesIO();self.w.save(b);return b.getvalue()

def report(r,d,limits,filters,trend=None):
    e=Export();e.table('Report Filters',pd.DataFrame(list(filters.items()),columns=['Filter','Value']));e.table('Inspection',r);e.table('Testing Detail',d)
    z=d.copy();z['Actual']=pd.to_numeric(z.Result.astype(str).str.replace(',','.',regex=False),errors='coerce');z[['STD Min','STD Max']]=pd.DataFrame([limits(v) for v in z['Ref Spec']],index=z.index,columns=[0,1]).astype(float)
    valid=z.Actual.notna()&(z['STD Min'].notna()|z['STD Max'].notna());z['OOS']=((z.Actual<z['STD Min'])|(z.Actual>z['STD Max'])).where(valid);e.table('Enriched Tests',z);e.table('OOS',z[z.OOS.eq(True)])
    margin=float(filters.get('Near limit %',10))/100; width=z['STD Max']-z['STD Min'];near=valid&z.OOS.eq(False)&width.gt(0)&((z.Actual-z['STD Min']<=margin*width)|(z['STD Max']-z.Actual<=margin*width));e.table('Near Limit',z[near]);e.table('Unassessable',z[~valid])
    m=r.groupby([r['Start Date'].dt.month,'Status']).size().unstack(fill_value=0).reindex(index=range(1,13),columns=['DITERIMA','KONSESI','DITOLAK'],fill_value=0);m['Unknown']=r.groupby(r['Start Date'].dt.month).size().reindex(range(1,13),fill_value=0)-m.sum(axis=1);m.index.name='Month';e.chart('Monthly Status',m.reset_index(),'Monthly Inspection Status','stack','Month','Inspections'); total=r.groupby(r['Start Date'].dt.month).size().reindex(range(1,13),fill_value=0);rate=(100*m.KONSESI/total.replace(0,float('nan'))).rename('Concession %');e.chart('Monthly Rate',rate.reset_index(),'Monthly Concession Rate','line','Month','%')
    q=r[r.Status.eq('KONSESI')];e.table('Concessions',q)
    for col,name in [('Description','Product'),('plant','Plant'),('Vendor No','Supplier')]:
        if col not in r:continue
        a=r.groupby(col,dropna=False).Status.agg(Inspection='size',Accepted=lambda s:s.eq('DITERIMA').sum(),Concession=lambda s:s.eq('KONSESI').sum(),Rejected=lambda s:s.eq('DITOLAK').sum()).reset_index();a['Rate %']=100*a.Concession/a.Inspection;a['Contribution %']=100*a.Concession/max(1,a.Concession.sum());e.table(name+' Scorecard',a);e.chart(name+' Rate',a[[col,'Rate %']],f'Concession Rate by {name}','bar',name,'%')
        if name=='Product':e.chart('Risk Matrix',a[['Contribution %','Rate %']],'Product Risk Matrix','scatter','Contribution %','Rate %')
    for col,name in [('Description','Product Pareto'),('keterangan konsesi','Reason Pareto')]:
        a=q[col].fillna('Unknown').value_counts().rename_axis('Item').reset_index(name='Count');a['Cumulative %']=100*a.Count.cumsum()/max(1,a.Count.sum());e.table(name+' Data',a);e.chart(name,a[['Item','Count']],name,'bar','Item','Concessions');e.chart(name+' Cumulative',a[['Item','Cumulative %']],name+' Cumulative','line','Item','%')
    e.table('Repeated Concessions',q.groupby(['Description','keterangan konsesi'],dropna=False).size().reset_index(name='Count'));e.table('OOS Matrix',(z.pivot_table(index='Description',columns='Param Uji',values='OOS',aggfunc='mean')*100).reset_index())
    if 'Lead Time (Minutes)' in r:
        t=r.assign(Minutes=pd.to_numeric(r['Lead Time (Minutes)'],errors='coerce'));t=t[t.Minutes.ge(0)];a=t.groupby('Description').Minutes.agg(['count','mean','median','max']).reset_index();e.table('Lead Time',a);e.chart('Lead Time Chart',a[['Description','mean']],'Average Inspection Lead Time','bar','Product','Minutes')
    if trend is not None and len(trend):
        e.table('Selected Trend Data',trend);e.chart('Selected Parameter Trend',trend[['Urutan','Actual','STD Min','STD Max']],str(trend['Param Uji'].iloc[0])+' Trend - '+str(trend.Description.iloc[0]),'line','Inspection sequence',str(trend['Param Uji'].iloc[0]))
    return e.bytes()
