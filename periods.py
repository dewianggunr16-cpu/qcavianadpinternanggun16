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


def add_clock(d):
    import datetime as dt
    def hour(v):
        if pd.isna(v): return None
        if isinstance(v,(dt.time,dt.datetime)): return v.hour
        if isinstance(v,(int,float)) and 0<=v<1: return int(v*24)
        import re
        m=re.fullmatch(r'(\d{1,2}):(\d{2})(?::\d{2}(?:\.\d+)?)?',str(v).strip())
        if m and int(m[1])<24 and int(m[2])<60:return int(m[1])
        return None
    d['Analysis Hour']=d['Start Time'].map(hour)
    # Explicit non-midnight timestamps can supply time when separate time is absent.
    t=d['Start Date']; embedded=t.dt.hour.where(t.ne(t.dt.normalize()))
    d['Analysis Hour']=d['Analysis Hour'].fillna(embedded)
    return d

def period_grid(r):
    return r.attrs.get('period_grid', sorted(r['Analysis Period'].dropna().unique()))

def analysis_axis(r,d,year,month,months,day=None,hour=None):
    import calendar
    r=r.copy(); d=d.copy(); grid=[]
    if hour is not None:
        r['Analysis Period']=r['Analysis Hour'].map(lambda h:f'{int(h):02d}:00' if pd.notna(h) else None)
        grid=[f'{hour:02d}:00']; axis='Selected Hour'
    elif day is not None:
        r['Analysis Period']=r['Analysis Hour'].map(lambda h:f'{int(h):02d}:00' if pd.notna(h) else None)
        grid=[f'{h:02d}:00' for h in range(24)]; axis='Hourly'
    elif month!='Satu tahun penuh':
        r['Analysis Period']=r['Start Date'].dt.strftime('%Y-%m-%d'); axis='Daily'
        if year!='Semua':
            m=months.index(month)+1; grid=[f'{year}-{m:02d}-{i:02d}' for i in range(1,calendar.monthrange(year,m)[1]+1)]
    else:
        axis='Monthly'
        if year!='Semua':grid=[f'{year}-{m:02d}' for m in range(1,13)]
    if not grid:grid=sorted(r['Analysis Period'].dropna().unique())
    d['Analysis Period']=d.key.map(r.set_index('key')['Analysis Period']); r.attrs['period_grid']=grid; d.attrs['period_grid']=grid
    return r,d,axis
