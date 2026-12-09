import io
from openpyxl import load_workbook
from openpyxl.utils import get_column_letter as L
from openpyxl.chart import LineChart,Reference
from openpyxl.styles import Font,PatternFill

def enrich(data,charts=None):
    w=load_workbook(io.BytesIO(data))
    def cols(s):return {c.value:L(c.column) for c in s[1]}
    for s in w:
        c=cols(s)
        if {'Inspection','Concession','Rate %','Contribution %'}<=c.keys():
            for i in range(2,s.max_row+1):
                a,b=c['Inspection'],c['Concession'];s[f'{c["Rate %"]}{i}']=f'=IFERROR(100*{b}{i}/{a}{i},0)';s[f'{c["Contribution %"]}{i}']=f'=IFERROR(100*{b}{i}/SUM({b}$2:{b}${s.max_row}),0)'
        if {'Count','Cumulative %'}<=c.keys():
            a=c['Count'];b=c['Cumulative %']
            for i in range(2,s.max_row+1):s[f'{b}{i}']=f'=IFERROR(100*SUM({a}$2:{a}{i})/SUM({a}$2:{a}${s.max_row}),0)'
        if s.title=='Enriched Tests' and {'Actual','STD Min','STD Max','OOS'}<=c.keys():
            a,b,h,o=[c[k] for k in ['Actual','STD Min','STD Max','OOS']]
            for i in range(2,s.max_row+1):s[f'{o}{i}']=f'=IF(OR(NOT(ISNUMBER({a}{i})),COUNT({b}{i}:{h}{i})=0),"",OR(AND(ISNUMBER({b}{i}),{a}{i}<{b}{i}),AND(ISNUMBER({h}{i}),{a}{i}>{h}{i})))'
    if 'Selected Parameter Trend' in w and 'Selected Trend Data' in w:
        s=w['Selected Parameter Trend'];t=w['Selected Trend Data'];c=cols(t);lo=c.get('Original STD Min');hi=c.get('Original STD Max')
        if lo and hi:
            for i in range(2,s.max_row+1):
                for j,k,fn in [(3,lo,'MIN'),(4,hi,'MAX')]:
                    ref=f"'Selected Trend Data'!{k}$2:{k}${t.max_row}";s.cell(i,j,f'=IF(COUNT({ref}),{fn}({ref}),"")')
    if 'Monthly Rate' in w and 'Monthly Status' in w:
        s=w['Monthly Rate'];t=w['Monthly Status'];c=cols(t)
        for i in range(2,s.max_row+1):s.cell(i,2,f'=IFERROR(100*\'Monthly Status\'!{c["KONSESI"]}{i}/SUM(\'Monthly Status\'!B{i}:E{i}),"")')
    if charts:
        import json
        from excel_export import Export
        import plotly.io as pio
        import numpy as np
        import base64
        def decode(v):
            if isinstance(v,dict) and 'bdata' in v:
                a=np.frombuffer(base64.b64decode(v['bdata']),dtype=v['dtype']); return a.reshape(tuple(map(int,v['shape'].split(',')))) if 'shape' in v else a
            return v
        for idx,(name,fig) in enumerate(charts.items,1):
            s=w.create_sheet(f'Chart Data {idx}');s.append(['Series','X','Y','Z']);
            for tr in fig.to_dict()['data']:
                xs=decode(tr.get('x'));ys=decode(tr.get('y'));zs=decode(tr.get('z'));
                if xs is None or ys is None:continue
                if isinstance(xs,dict) or isinstance(ys,dict):continue
                if zs is not None and not isinstance(zs,dict):
                    for yi,y in enumerate(ys):
                        for xi,x in enumerate(xs):s.append([str(tr.get('name','')),str(x),str(y),float(zs[yi][xi]) if zs[yi][xi] is not None and np.isfinite(zs[yi][xi]) else None])
                else:
                    for x,y in zip(xs,ys):
                        try:s.append([str(tr.get('name','')),str(x),float(y) if y is not None else None])
                        except (ValueError,TypeError):s.append([str(tr.get('name','')),str(x),str(y)])
    for s in w:
        for c in s[1]:c.font=Font(bold=True,color='FFFFFF');c.fill=PatternFill('solid',fgColor='17695E')
        s.freeze_panes='B2'
    b=io.BytesIO();w.save(b);return b.getvalue()
