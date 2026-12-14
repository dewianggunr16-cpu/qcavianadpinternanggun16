import pandas as pd
import numpy as np
import re

BAD=r'\b(?:rework|reject(?:ed)?|ditolak|konsesi|concession|adjustment|retest|ulang)\b'
KEYS={'Batch':['plant','Kode Item','Batch No'],'Inspection':['plant','Inspection No'],'Parameter':['plant','Kode Item','Batch No','Param Uji']}
def valid(s):
    return s.notna() & ~s.astype(str).str.strip().str.lower().isin(['','nan','none','<na>','tidak tercatat','unknown'])
def classify(d,level,use_frequency=False,required=None):
    from rft import flags
    x=d.copy(); keys=KEYS[level]; x['Valid ID']=True
    for k in keys:x['Valid ID'] &= valid(x[k])
    if level=='Inspection':x['Valid ID'] &= ~x['Inspection No'].astype(str).str.startswith(('ROW-','MISSING-ROW-'))
    cols=['plant','Kode Item','Batch No','Inspection No','Param Uji','Ref Spec','Result','Status','Keterangan QC','Frekuensi','First Pass','Parameter First Pass','Parameter Frequency','Parameter Status','Start Date','Start Time','Rework Required','Recheck Required','keterangan konsesi','Non-RFT Reason']
    cols=[c for c in cols if c in x]; duplicates=x.duplicated(cols,keep='first'); # Identical records are flagged, not removed: they may be real retests.
    def spec(row):
        s=str(row['Ref Spec']).strip().replace(',','.').replace('−','-'); v=str(row.Result).strip().replace(',','.'); n=r'[-+]?\d+(?:\.\d+)?'
        try:a=float(v)
        except ValueError:
            if s.lower() in ['yes','no','pass','fail'] and v.lower() in ['yes','no','pass','fail']:return float(s.lower()==v.lower())
            return np.nan
        m=re.fullmatch(rf'({n})\s*(?:[-–—]|to|s/d)\s*({n})',s,re.I)
        if m:return float(float(m[1])<=a<=float(m[2])) if float(m[1])<=float(m[2]) else np.nan
        m=re.fullmatch(rf'(>=|<=|≥|≤|>|<|max|min)\s*({n})',s,re.I)
        if m:
            op=m[1].lower(); b=float(m[2]);return float(a>=b if op in ['>=','≥','min'] else a<=b if op in ['<=','≤','max'] else a>b if op=='>' else a<b)
        return np.nan
    x['Spec Pass']=x.apply(spec,axis=1)
    param=level=='Parameter'; f=flags(x['Parameter First Pass' if param else 'First Pass']); freq=pd.to_numeric(x['Parameter Frequency' if param else 'Frekuensi'],errors='coerce'); freq=freq.where(freq.ge(1)&freq.mod(1).eq(0))
    if not param and not use_frequency:freq[:]=np.nan
    status=x['Parameter Status' if param else 'Status'].astype(str).str.upper().str.strip(); accepted=status.isin(['ACC','ACCEPT','ACCEPTED','DITERIMA','PASS']); bad=status.str.contains(BAD,case=False,regex=True)
    if not param:
        bad |= x['Keterangan QC'].astype(str).str.contains(BAD,case=False,regex=True)|x['keterangan konsesi'].astype(str).str.contains(BAD,case=False,regex=True)|x['Non-RFT Reason'].astype(str).str.contains(BAD,case=False,regex=True)|flags(x['Rework Required']).eq(1)|flags(x['Recheck Required']).eq(1)
    x['Failure']=bad|f.eq(0)|freq.gt(1)|x['Spec Pass'].eq(0)
    x['Pass Evidence']=(f.eq(1)|freq.eq(1)) & (accepted| (param & f.eq(1))) & x['Spec Pass'].eq(1)
    x['Reason']=np.select([bad,freq.gt(1),x['Spec Pass'].eq(0),f.eq(0)],['QC failure / rework / concession','Repeated testing','Out of specification','Explicit first-pass failure'],default='')
    rows=[]
    for _,g in x[x['Valid ID']].groupby(keys,dropna=False,sort=False):
        a=g.sort_values(['Start Date','Analysis Hour'],na_position='last',kind='stable').iloc[0]; fail=g.Failure.any(); complete=g['Pass Evidence'].all(); missing=[]
        if level=='Batch':
            expected=(required or {}).get(str(a['Kode Item']),set()); missing=sorted(expected-set(g['Param Uji'].astype(str))); complete=complete and bool(expected) and not missing
        if level=='Batch' and g['Inspection No'].nunique()>1: complete=False
        if level=='Parameter' and len(g)>1: complete=False
        flag=0 if fail else 1 if complete else np.nan
        row={k:a[k] for k in set(keys+['Production','Description','Kategori','Analysis Period','Vendor No','Batch No','plant']) if k in a}; row.update({'RFT Flag':flag,'RFT Evidence': ' | '.join(sorted(set(g.Reason)-{''})) if fail else 'Verified first pass' if complete else 'Missing required parameters / first-pass or specification evidence','Missing Required':', '.join(missing),'Rows':len(g),'Period':a.get('Analysis Period')}); rows.append(row)
    out=pd.DataFrame(rows,columns=list(dict.fromkeys(keys+['Production','Description','Kategori','Analysis Period','Vendor No','Batch No','plant','RFT Flag','RFT Evidence','Missing Required','Rows','Period'])))
    out['Classification']=np.select([out['RFT Flag'].eq(1),out['RFT Flag'].eq(0)],['RFT','Non-RFT'],default='Data Insufficient')
    report=pd.DataFrame({'Check':['Input rows','Potential exact duplicates (retained)','Rows missing unique identifier','Unvalidated specification rows','Evaluable unique units','Data Insufficient units'],'Count':[len(d),int(duplicates.sum()),int((~x['Valid ID']).sum()),int(x['Spec Pass'].isna().sum()),int(out['RFT Flag'].count()),int(out['RFT Flag'].isna().sum())]})
    return out,report
