import pandas as pd
from universal import prepare

def combine(sources, separate_ids=True):
    parts=[]
    for i,(name,sheet,raw,m) in enumerate(sources):
        if len(set(v for v in m.values() if v is not None)) != sum(v is not None for v in m.values()):
            raise ValueError('Satu kolom sumber dipetakan lebih dari sekali: '+name)
        d=prepare(raw.reset_index(drop=True),m)
        d['Source File']=name; d['Source Sheet']=sheet; d['Source Row']=range(2,len(d)+2)
        if separate_ids:
            d['key']=str(i)+'|'+d['key']
        else:
            missing=d['Inspection No'].astype(str).str.startswith(('ROW-','MISSING-ROW-'))
            d.loc[missing,'key']=str(i)+'|'+d.loc[missing,'key']
        parts.append(d)
    return pd.concat(parts,ignore_index=True,sort=False)
