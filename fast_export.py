import io, re, math
import pandas as pd
from openpyxl import Workbook
from openpyxl.cell import WriteOnlyCell
from openpyxl.styles import Font, PatternFill
from openpyxl.utils import get_column_letter as L
from openpyxl.chart import LineChart, BarChart, ScatterChart, Reference, Series

def fast_report(r,d,limits,filters,trend,tables,charts):
    w=Workbook(write_only=True); header=Font(bold=True,color='FFFFFF'); fill=PatternFill('solid',fgColor='17695E')
    def clean(v):
        if pd.isna(v):return None
        if hasattr(v,'item') and not isinstance(v,str):v=v.item()
        if isinstance(v,pd.Timestamp):v=v.to_pydatetime()
        if isinstance(v,float) and not math.isfinite(v):return None
        return v
    def table(name,a,formula=None,kind=None,title=None):
        a=pd.DataFrame(a); name=re.sub(r'[\\/*?:\[\]]','_',name)[:31];base=name;i=2
        while name in w.sheetnames:name=base[:27]+str(i);i+=1
        s=w.create_sheet(name);s.freeze_panes='B2';c={str(k):L(j+1) for j,k in enumerate(a.columns)}; end=len(a)+1
        for j,k in enumerate(a.columns,1):s.column_dimensions[L(j)].width=min(42,max(15,len(str(k))+3))
        s.auto_filter.ref=f'A1:{L(max(1,len(c)))}{end}'; h=[]
        for k in a.columns:
            v=WriteOnlyCell(s,value=str(k));v.font=header;v.fill=fill;h.append(v)
        s.append(h)
        for i,row in enumerate(a.itertuples(index=False,name=None),2):
            fs=formula(c,i,end) if formula else {}; out=[]
            for k,v in zip(a.columns,row):
                if k in fs:out.append(fs[k]);continue
                v=clean(v)
                if isinstance(v,str):cell=WriteOnlyCell(s,value=v);cell.data_type='s';out.append(cell)
                else:out.append(v)
            s.append(out)
        if kind and len(a) and len(c)>1:
            chart=BarChart() if kind=='bar' else LineChart();chart.title=title or name;chart.width=25;chart.height=13;chart.add_data(Reference(s,min_col=2,max_col=len(c),min_row=1,max_row=end),titles_from_data=True);chart.set_categories(Reference(s,min_col=1,min_row=2,max_row=end));s.add_chart(chart,L(len(c)+2)+'2')
        return name
    def formulas(c,i,end):
        f={}; cell=lambda k:f'{c[k]}{i}'
        for dest,num,den in [('Rate %','Concession','Inspection'),('RFT %','Passed','Known'),('Coverage %','Known','Total'),('Acceptance %','Accepted','Inspection'),('Rejection %','Rejected','Inspection')]:
            if {dest,num,den}<=c.keys():f[dest]=f'=IFERROR(100*{cell(num)}/{cell(den)},"")'
        if {'Contribution %','Concession'}<=c.keys():f['Contribution %']=f'=IFERROR(100*{cell("Concession")}/SUM({c["Concession"]}$2:{c["Concession"]}${end}),"")'
        if {'Gap pp','RFT %','Target %'}<=c.keys():f['Gap pp']=f'=IF(ISNUMBER({cell("RFT %")}),{cell("RFT %")}-{cell("Target %")},"")'
        if {'Actual','LSL','USL','OOS'}<=c.keys():
            a,l,u=map(cell,['Actual','LSL','USL']);f['OOS']=f'=IF(OR(NOT(ISNUMBER({a})),COUNT({l},{u})=0),"",--OR(AND(ISNUMBER({l}),{a}<{l}),AND(ISNUMBER({u}),{a}>{u})))'
            if 'Deviation' in c:f['Deviation']=f'=IF(ISNUMBER({cell("OOS")}),MAX(0,IF(ISNUMBER({l}),{l}-{a},0),IF(ISNUMBER({u}),{a}-{u},0)),"")'
        return f
    table('Filters',pd.DataFrame(filters.items(),columns=['Filter','Value']));table('Inspection',r);table('Testing Detail',d)
    for name,a in tables.items():
        a=a.copy()
        if {'Inspection','Accepted','Rejected'}<=set(a):a['Acceptance %']=100*a.Accepted/a.Inspection;a['Rejection %']=100*a.Rejected/a.Inspection
        table(name,a,formulas)
        if 'RFT %' in a and len(a) and 'Period' in name:table(name+' Chart',a[[a.columns[0],'RFT %']].merge(a[[a.columns[0],'Passed','Known']],on=a.columns[0])[[a.columns[0],'RFT %','Passed','Known']],formulas,kind='line' if 'Period' in name else None)
    if trend is not None and len(trend):
        a=trend[['Urutan','Actual','STD Min','STD Max','Original STD Min','Original STD Max']].copy()
        def envelope(c,i,end):
            return {k:f'=IF(COUNT({c[orig]}$2:{c[orig]}${end}),{fn}({c[orig]}$2:{c[orig]}${end}),"")' for k,orig,fn in [('STD Min','Original STD Min','MIN'),('STD Max','Original STD Max','MAX')]}
        table('Trend Calculations',a,envelope)
        s=w['Trend Calculations'];ch=LineChart();ch.title='Actual vs constant specification';ch.add_data(Reference(s,min_col=2,max_col=4,min_row=1,max_row=len(a)+1),titles_from_data=True);ch.set_categories(Reference(s,min_col=1,min_row=2,max_row=len(a)+1));ch.width=25;ch.height=13;s.add_chart(ch,'H2')
    for idx,(name,fig) in enumerate(charts.items,1):
        for j,tr in enumerate(fig.data,1):
            x=getattr(tr,'x',None);y=getattr(tr,'y',None)
            if x is None or y is None or len(x)!=len(y) or tr.type not in ('scatter','bar'):continue
            a=pd.DataFrame({'X':list(x),'Y':list(y)});table(f'Chart {idx}-{j}',a,kind='bar' if tr.type=='bar' else 'line',title=str(fig.layout.title.text or name)+' '+str(tr.name or ''))
    table('Method Notes',pd.DataFrame([('RFT','Explicit first-pass / known evidence; conflicts excluded'),('STD envelope','MIN original LSL; MAX original USL; visual only'),('OOS','Original row specification'),('Statistics','Python outputs are snapshots; formulas for rates and row compliance are live'),('Charts','Native charts for supported series; complete Plotly charts in ZIP')],columns=['Method','Definition']))
    b=io.BytesIO();w.save(b);return b.getvalue()
