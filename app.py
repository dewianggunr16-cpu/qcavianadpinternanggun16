import streamlit as st
import pandas as pd
import re, io
import plotly.express as px
import plotly.graph_objects as go

st.set_page_config(page_title='QC Intelligence',layout='wide')
CATS={'Incoming Material':['Non-Category','Raw Material','Packaging','Kaleng','Colorant'],'Intermediate':['Pigment/Pasta','Tinting Base'],'In-Process Water Based':['Interior Paint','Exterior Paint','Waterproofing','Primer'],'In-Process Solvent Based':['Synthetic Paint','Industrial Paint','Zinc Chromate','Primer']}
MONTHS=['Januari','Februari','Maret','April','Mei','Juni','Juli','Agustus','September','Oktober','November','Desember']
def load(data,sheet):
    d=pd.read_excel(io.BytesIO(data),sheet_name=sheet,dtype={'Inspection No':str,'Batch No':str}); d.columns=d.columns.str.strip()
    required=['Inspection No','plant','Description','Start Date','Status','Param Uji','Ref Spec','Result','Batch No','Category RM','keterangan konsesi']
    missing=set(required)-set(d.columns)
    if missing: raise ValueError('Kolom tidak tersedia: '+', '.join(sorted(missing)))
    d=d.dropna(subset=['Inspection No']).copy(); d['Start Date']=pd.to_datetime(d['Start Date'],errors='coerce'); d['Status']=d['Status'].astype(str).str.strip().str.upper().replace({'DIKONSESI':'KONSESI'}); d['key']=d['plant'].astype(str)+'|'+d['Inspection No'].astype(str); return d

def limits(s):
    n=r'[-+]?\d+(?:\.\d+)?'; s=str(s).strip().replace(',','.').replace('−','-')
    m=re.fullmatch(rf'({n})\s*(?:[-–—]|to|s/d)\s*({n})',s,re.I)
    if m: return tuple(sorted(map(float,m.groups())))
    m=re.fullmatch(rf'(>=|<=|≥|≤|min|max)\s*({n})(?:\s+[a-zA-Z%/]+)?',s,re.I)
    if m:return (float(m[2]),None) if m[1].lower() in ('>=','≥','min') else (None,float(m[2]))
    m=re.fullmatch(rf'({n})\s*±\s*({n})',s)
    if m and float(m[2])>=0:return float(m[1])-float(m[2]),float(m[1])+float(m[2])
    return None,None

def download(d,name):
    st.download_button('Export '+name,d.to_csv(index=False).encode('utf-8-sig'),name+'.csv','text/csv')

st.title('QC INTELLIGENCE V5.0 | QC Analytics Pro')
f=st.sidebar.file_uploader('Upload Excel atau CSV',type=['xlsx','xlsm','xls','csv','txt','json','parquet'])
if not f: st.info('Upload data untuk memulai.'); st.stop()
from universal import read,mapping,prepare
try:
    frames=read(f.getvalue(),f.name)
    if not frames: raise ValueError('Tidak ada tabel berisi data.')
    detail=max(frames,key=lambda k:(sum(v is not None for v in mapping(frames[k]).values()),len(frames[k])))
    raw=frames[detail]; m=mapping(raw)
    with st.expander('Pemetaan kolom otomatis (opsional)',expanded=False):
        detail=st.selectbox('Sheet yang dianalisis',list(frames),index=list(frames).index(detail));raw=frames[detail];m=mapping(raw)
        for k,v in m.items():
            opts=[None]+list(raw.columns);m[k]=st.selectbox(k,opts,index=opts.index(v),key='map_'+k,format_func=lambda x:'Tidak tersedia' if x is None else str(x))
    st.caption('Sheet: '+detail)
    if not all(m[k] is not None for k in ['Description','Param Uji','Result']):
        from generic import generic
        generic(raw);st.info('Analisis QC lengkap membutuhkan kolom produk, parameter dan hasil. Gunakan pemetaan jika nama kolom berbeda.');st.stop()
    d=prepare(raw,m);summary='Agregasi detail';section='Otomatis';r=d.assign(rank=d.Status.map({'DITERIMA':1,'KONSESI':2,'DITOLAK':3}).fillna(0)).sort_values('rank',ascending=False).drop_duplicates('key').copy()
    if m['Inspection No'] is None:st.warning('Tidak ada ID inspeksi: satu baris dianggap satu observasi, bukan jumlah inspeksi tervalidasi.')
except Exception as exc:st.error(str(exc));st.stop()
r['Kategori']=r['Category RM'].fillna('Tidak diketahui'); r.loc[r.Description.astype(str).str.startswith('Colorant',na=False),'Kategori']='Colorant'
a,b1,c,e,g=st.columns(5)
plant=a.selectbox('Plant',['Semua']+sorted(r.plant.unique())); years=sorted(r['Start Date'].dt.year.dropna().astype(int).unique(),reverse=True)
year=b1.selectbox('Tahun',['Semua']+years); month=c.selectbox('Periode',['Satu tahun penuh']+MONTHS)
if year!='Semua':r=r[r['Start Date'].dt.year.eq(year)]
if month!='Satu tahun penuh':r=r[r['Start Date'].dt.month.eq(MONTHS.index(month)+1)]
if plant!='Semua':r=r[r.plant.eq(plant)]
cat=e.selectbox('Kategori',['Semua']+sorted(r.Kategori.unique()))
if cat!='Semua':r=r[r.Kategori.eq(cat)]
prod=g.selectbox('Produk',['Semua']+sorted(r.Description.dropna().unique()))
if prod!='Semua':r=r[r.Description.eq(prod)]
d=d[d.key.isin(r.key)].copy();
if r.empty:st.warning('Tidak ada data pada filter ini.');st.stop()
n=len(r); counts=r.Status.value_counts(); accepted=counts.get('DITERIMA',0); cons=counts.get('KONSESI',0); rej=counts.get('DITOLAK',0)
for col,(label,val) in zip(st.columns(6),[('Inspeksi',n),('Diterima',accepted),('Konsesi',cons),('Ditolak',rej),('Concession rate',f'{cons/n:.2%}' if n else 'N/A'),('RFT',f'{r["First Pass"].astype(str).str.lower().map({"yes":1,"no":0,"true":1,"false":0,"1":1,"0":0}).mean():.1%}' if 'First Pass' in r and r['First Pass'].astype(str).str.lower().isin(['yes','no','true','false','1','0']).any() else 'N/A')]):col.metric(label,val)
st.caption(f'{len(d):,} baris pengujian • RFT memerlukan first pass eksplisit. Status tidak dikenal: {n-accepted-cons-rej}.')
from chart_download import Charts
charts=Charts()
selected_trend=None
t1,t2,t3,t4=st.tabs(['Overview','Inspection Data','Parameter Trend','Concession Analysis'])
with t1:
    m=r.assign(Bulan=r['Start Date'].dt.month).groupby('Bulan').Status.value_counts().unstack(fill_value=0).reindex(range(1,13),fill_value=0); m=m.reindex(columns=['DITERIMA','KONSESI','DITOLAK'],fill_value=0); m.index=MONTHS
    charts.plot(px.bar(m,barmode='stack',title='Status inspeksi per bulan'),use_container_width=True)
    totals=r.groupby(r['Start Date'].dt.month).size().reindex(range(1,13),fill_value=0); totals.index=MONTHS
    charts.plot(px.line((m.KONSESI/totals.replace(0,float('nan'))*100).rename('Konsesi (%)'),markers=True,title='Monthly Concession Rate'),use_container_width=True)
with t2:
    st.dataframe(r.drop(columns='key'),use_container_width=True); download(r.drop(columns='key'),'inspection')
    st.subheader('Detail seluruh parameter'); st.dataframe(d.drop(columns='key'),use_container_width=True); download(d.drop(columns='key'),'parameter')
with t3:
    products=sorted(d.Description.dropna().unique());
    if products:
        p=st.selectbox('Produk untuk grafik spesifikasi',products); dd=d[d.Description.eq(p)]; params=sorted(dd['Param Uji'].dropna().unique());
        if params:
            par=st.selectbox('Parameter (nama asli Excel)',params); x=dd[dd['Param Uji'].eq(par)].sort_values(['Start Date','Inspection No']).copy(); x['Actual']=pd.to_numeric(x.Result.astype(str).str.replace(',','.',regex=False),errors='coerce'); x[['STD Min','STD Max']]=pd.DataFrame([limits(v) for v in x['Ref Spec']],index=x.index,columns=[0,1]); x[['STD Min','STD Max']]=x[['STD Min','STD Max']].astype(float); x=x.reset_index(drop=True); x['Urutan']=x.index+1
            from spec_envelope import constant_limits
            x=constant_limits(x)
            selected_trend=x.copy()
            fig=go.Figure();
            for k in ['Actual','STD Min','STD Max']:fig.add_scatter(x=x.Urutan,y=x[k],name=k,mode='lines+markers' if k=='Actual' else 'lines',connectgaps=False,text=x['Batch No'])
            fig.update_layout(title=f'{par} Trend — {p} | Actual vs Standard Specification',xaxis_title='Urutan pengujian',yaxis_title=par); charts.plot(fig,use_container_width=True)
            st.caption('STD Min = batas bawah terendah; STD Max = batas atas tertinggi dari Ref Spec produk dan parameter dalam filter aktif. Garis ini adalah envelope visual, bukan standar penerimaan setiap batch. OOS tetap memakai Ref Spec asli per baris.'); st.dataframe(x.drop(columns='key'),use_container_width=True); download(x.drop(columns='key'),'trend')
with t4:
    q=r[r.Status.eq('KONSESI')]; reasons=q['keterangan konsesi'].fillna('Tidak tercatat').value_counts().rename_axis('Alasan').reset_index(name='Inspeksi'); charts.plot(px.bar(reasons,x='Inspeksi',y='Alasan',orientation='h',title='Concession reasons'),use_container_width=True); st.dataframe(q.drop(columns='key'),use_container_width=True); download(q.drop(columns='key'),'concession')
    z=d.copy(); z['Actual']=pd.to_numeric(z.Result.astype(str).str.replace(',','.',regex=False),errors='coerce'); z[['STD Min','STD Max']]=pd.DataFrame([limits(v) for v in z['Ref Spec']],index=z.index,columns=[0,1]).astype(float); bad=z[(z.Actual<z['STD Min'])|(z.Actual>z['STD Max'])]; st.subheader('Parameter di luar spesifikasi'); st.dataframe(bad.drop(columns='key'),use_container_width=True); download(bad.drop(columns='key'),'out_of_spec')

st.header('Advanced QC Analytics & Decision Support')
from advanced import advanced
advanced(r,d,limits,charts)
from pro import workspace,append_report
pro_tables=workspace(d,charts)

from excel_export import report
import hashlib
st.header('Download hasil analisis')
st.caption('File diunduh melalui browser ke folder Downloads atau lokasi yang dipilih. Klik ikon kamera pada setiap grafik untuk PNG.')
filters={'Plant':plant,'QC Section':section,'Year':year,'Period':month,'Category':cat,'Product':prod,'Source':f.name,'Near limit %':st.session_state.get('near_margin',10)}
signature=hashlib.sha256((str(filters)+detail+summary+hashlib.sha256(f.getvalue()).hexdigest()+''.join(fig.to_json() for _,fig in charts.items)).encode()).hexdigest()
if st.session_state.get('export_signature')!=signature:
    st.session_state.pop('qc_excel',None); st.session_state.pop('qc_zip',None)
if st.button('Siapkan file Excel dan seluruh grafik'):
    with st.spinner('Menyiapkan laporan...'):
        try:
            excel=report(r,d,limits,filters,selected_trend)
            from formulas import enrich
            excel=enrich(excel,charts)
            excel=append_report(excel,raw,d,pro_tables,mapping(raw))
            st.session_state['qc_excel']=excel
            st.session_state['qc_zip']=charts.archive(excel)
            st.session_state['export_signature']=signature
        except Exception as exc: st.error(f'Export gagal: {exc}')
if st.session_state.get('export_signature')==signature and 'qc_excel' in st.session_state:
    name=f'QC_{plant}_{year}_{month.replace(" ","_")}'
    st.download_button('Download Excel (.xlsx)',st.session_state['qc_excel'],name+'.xlsx','application/vnd.openxmlformats-officedocument.spreadsheetml.sheet')
    st.download_button('Download semua laporan dan grafik (.zip)',st.session_state['qc_zip'],name+'.zip','application/zip')
