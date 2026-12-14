import pandas as pd, io, re
ALIASES={'Inspection No':['inspection no','inspection id','no inspeksi','nomor inspeksi','spk'],'plant':['plant','pabrik','site'],'Description':['description','produk','product','item','material','nama produk'],'Start Date':['start date','tanggal','date','tanggal inspeksi'],'Status':['status','status penerimaan','decision'],'Param Uji':['param uji','parameter','test parameter'],'Ref Spec':['ref spec','specification','standar','spesifikasi','spec'],'Result':['result','actual','hasil','hasil uji','nilai'],'Batch No':['batch no','batch','lot'],'Category RM':['category rm','category','kategori'],'keterangan konsesi':['keterangan konsesi','alasan konsesi','concession reason'],'Vendor No':['vendor no','vendor','supplier'],'Lead Time (Minutes)':['lead time (minutes)','lead time','durasi'],'First Pass':['first pass','rft','first pass yield','right first time','first pass status','lulus pertama'],'Rework Required':['rework required','rework'],'Recheck Required':['recheck required','recheck']}
ALIASES.update({'Frekuensi':['frekuensi','frequency','test cycles','attempt count'],'Production':['production name','nama tempat produksi','nama produksi','production','produksi','bagian produksi','production line','line produksi','production location','tempat produksi','lokasi produksi','nama tempat produksi','nama produksi','area produksi','production area','gedung produksi','work center','workcenter'],'Non-RFT Reason':['non-rft reason','non rft reason','failure reason','alasan non rft','alasan gagal','keterangan gagal']})
ALIASES.update({'Start Time':['start time','jam mulai','waktu mulai','jam pengujian','time']})
ALIASES.update({'Month':['bulan','month','periode bulan'],'Year':['tahun','year']})
ALIASES.update({'Kode Item':['kode item','item code','product code','material code'],'Keterangan QC':['keterangan qc','keterangan hasil test','qc remarks'],'Parameter First Pass':['parameter first pass','parameter rft'],'Parameter Frequency':['parameter frequency','frekuensi parameter','parameter attempts'],'Parameter Status':['parameter status','status parameter']})
def norm(s):return re.sub(r'[^a-z0-9]','',str(s).lower())
def read(data,name):
    if name.lower().endswith('.csv'): return {'CSV':pd.read_csv(io.BytesIO(data),sep=None,engine='python')}
    return {k:v for k,v in pd.read_excel(io.BytesIO(data),sheet_name=None).items() if not v.empty}
def mapping(d):
    lookup={norm(c):c for c in d.columns}; return {k:next((lookup[norm(a)] for a in v if norm(a) in lookup),None) for k,v in ALIASES.items()}
def prepare(raw,m):
    d=raw.rename(columns={v:k for k,v in m.items() if v is not None}).copy()
    for k in ALIASES:
        if k not in d:d[k]=pd.NA
    if m['Inspection No'] is None:d['Inspection No']=['ROW-'+str(i+1) for i in range(len(d))]
    else:
        missing=d['Inspection No'].isna(); d.loc[missing,'Inspection No']=['MISSING-ROW-'+str(i) for i in d.index[missing]]
    for k in ['plant','Description','Category RM','Param Uji','Batch No','Vendor No','keterangan konsesi','Production','Non-RFT Reason']:d[k]=d[k].fillna('Tidak tercatat').astype(str)
    d['Production Original']=d['Production']
    region=d['Production'].str.extract(r'(?i)\b(sidoarjo|cirebon|serang)\b',expand=False).str.lower()
    inferred=region.map({'sidoarjo':'AAP','cirebon':'AAC','serang':'AAS'})
    d['Plant Original']=d['plant']; d['Plant Mapping Conflict']=inferred.notna() & d.plant.ne('Tidak tercatat') & d.plant.str.upper().ne(inferred)
    d['plant']=inferred.fillna(d['plant'])
    d['Production']=d['Production'].map(normalize_production)
    d['Start Date']=pd.to_datetime(d['Start Date'],errors='coerce');d['Status']=d.Status.fillna('UNKNOWN').astype(str).str.strip().str.upper().replace({'ACC':'DITERIMA','ACCEPTED':'DITERIMA','ACCEPT':'DITERIMA','REJECTED':'DITOLAK','REJECT':'DITOLAK','CONCESSION':'KONSESI','DIKONSESI':'KONSESI','PASS':'DITERIMA','FAIL':'DITOLAK'});d['key']=d.plant+'|'+d['Inspection No'].astype(str)
    from periods import add_period, add_clock
    return add_clock(add_period(d))


def normalize_production(value):
    text=str(value).strip()
    aliases={'me':'Merapi','merapi':'Merapi','se':'Semeru','semeru':'Semeru','te':'Tengger','tengger':'Tengger','ij':'Ijen','ijen':'Ijen'}
    text=re.sub(r'(?i)\s*[-–—,/]?\s*\b(sidoarjo|cirebon|serang)\b\s*$', '', text).strip(' -')
    text=re.sub(r'(?i)^produksi\s+', '', text).strip()
    name=aliases.get(text.casefold(),text)
    return 'Produksi '+name if name and name.casefold() not in ('produksi','tidak tercatat') else (name or 'Tidak tercatat')
