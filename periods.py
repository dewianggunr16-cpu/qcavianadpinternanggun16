import pandas as pd

def add_period(d):
    names='januari februari maret april mei juni juli agustus september oktober november desember'.split()
    en='january february march april may june july august september october november december'.split()
    lookup={k:i+1 for seq in [names,en] for i,v in enumerate(seq) for k in [v,v[:3]]}
    m=d['Month'].astype(str).str.strip().str.lower(); month=pd.to_numeric(m,errors='coerce').fillna(m.map(lookup)); month=month.where(month.between(1,12)&month.mod(1).eq(0))
    year=pd.to_numeric(d['Year'],errors='coerce'); year=year.where(year.between(1900,2200)&year.mod(1).eq(0))
    d['Analysis Month']=d['Start Date'].dt.month.fillna(month); d['Analysis Year']=d['Start Date'].dt.year.fillna(year)
    d['Analysis Period']=pd.Series([f'{int(y):04d}-{int(m):02d}' if pd.notna(y) and pd.notna(m) else f'Unknown year-{int(m):02d}' if pd.notna(m) else None for y,m in zip(d['Analysis Year'],d['Analysis Month'])],index=d.index)
    return d


def analysis_axis(r,d,year,month,months):
    r=r.copy(); d=d.copy()
    daily=month!='Satu tahun penuh'
    if daily:
        r['Analysis Period']=r['Start Date'].dt.strftime('%Y-%m-%d')
        # Missing exact dates must not be invented.
    d['Analysis Period']=d.key.map(r.set_index('key')['Analysis Period'])
    return r,d,'Daily' if daily else 'Monthly'
