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
    m=re.fullmatch(rf'(>=|<=|≥|≤)\s*({n})',s)
    if m:return (float(m[2]),None) if m[1] in ('>=','≥') else (None,float(m[2]))
    return None,None

def download(d,name):
    st.download_button('Export '+name,d.to_csv(index=False).encode('utf-8-sig'),name+'.csv','text/csv')

from visual import navigate
workspace=navigate()
if workspace=='Dashboard': st.stop()
if workspace=='Retain Analytics':
    from retain import render_retain
    render_retain()
    st.stop()
st.header(workspace)
import hashlib
if st.sidebar.button('Change Dataset / Reset'):
    generation=st.session_state.get('upload_generation',0)+1
    for k in list(st.session_state):
        if k not in ('workspace_nav','retain_demo'): del st.session_state[k]
    st.session_state['upload_generation']=generation
    st.rerun()
files=st.sidebar.file_uploader('Upload beberapa Excel atau CSV',type=['xlsx','xlsm','xls','csv'],accept_multiple_files=True,key='upload_'+str(st.session_state.get('upload_generation',0)))
if not files: st.info('Upload data untuk memulai.'); st.stop()
from universal import read,mapping,prepare
from multi_upload import combine
try:
    sources=[]; fingerprints=[]; seen=set()
    for i,f in enumerate(files):
        digest=hashlib.sha256(f.getvalue()).hexdigest()
        if digest in seen:
            st.warning('File identik dilewati: '+f.name); continue
        seen.add(digest); fingerprints.append(digest)
        frames=st.cache_data(read,show_spinner=False)(f.getvalue(),f.name)
        if not frames: raise ValueError('Tidak ada tabel: '+f.name)
        detail=max(frames,key=lambda k:(sum(v is not None for v in mapping(frames[k]).values()),len(frames[k])))
        with st.expander('Sheet dan pemetaan: '+f.name):
            detail=st.selectbox('Sheet yang dianalisis',list(frames),index=list(frames).index(detail),key='sheet_'+digest)
            raw=frames[detail]; m=mapping(raw)
            for k,v in m.items():
                opts=[None]+list(raw.columns); m[k]=st.selectbox(k,opts,index=opts.index(v),key='map_'+digest+detail+k,format_func=lambda x:'Tidak tersedia' if x is None else str(x))
        sources.append((f.name,detail,raw,m))
    separate_ids=st.checkbox('ID inspeksi terpisah per file (untuk file independen)',value=True,help='Nonaktifkan hanya jika ID plant + inspeksi yang sama memang merujuk inspeksi yang sama. Baris pengujian tetap digabung tanpa deduplikasi otomatis.')
    use_frequency=st.checkbox('Gunakan Frekuensi sebagai jumlah siklus pengujian (konfirmasi definisi QC)',value=False,disabled=not any(x[3]['Frekuensi'] is not None for x in sources))
    mapping_signature=str([(x[0],x[1],x[3]) for x in sources]); detail='; '.join(x[1] for x in sources)
    source_names='; '.join(x[0] for x in sources)
    config=hashlib.sha256(str((fingerprints,mapping_signature,use_frequency,separate_ids,workspace)).encode()).hexdigest()
    if st.session_state.get('started_config')!=config:
        for k in ['qc_excel','qc_zip','export_signature']: st.session_state.pop(k,None)
        st.dataframe(pd.DataFrame([{'File':x[0],'Sheet':x[1],'Rows':len(x[2])} for x in sources]))
        if not st.button('START ANALYSIS',type='primary'): st.stop()
        st.session_state['started_config']=config
    st.sidebar.success('Analisis aktif')
    if st.sidebar.button('Stop / Ubah konfigurasi'):
        st.session_state.pop('started_config',None);st.rerun()
    if not any(x[3][k] is not None for x in sources for k in ['Status','First Pass','Param Uji','Result']):
        from generic import generic
        generic(pd.concat([x[2].assign(**{'Source File':x[0]}) for x in sources],ignore_index=True));st.stop()
    d=combine(sources,separate_ids);summary='Agregasi detail';section='Otomatis';r=d.assign(rank=d.Status.map({'DITERIMA':1,'KONSESI':2,'DITOLAK':3}).fillna(0)).sort_values('rank',ascending=False).drop_duplicates('key').copy()
    if any(x[3]['Inspection No'] is None for x in sources):st.warning('Sebagian file tidak memiliki ID inspeksi; satu baris dianggap satu observasi.')
    if not separate_ids:st.warning('ID sama lintas file digabung. Pastikan file tidak berisi pengujian yang tumpang tindih.')
    m={'Production':next((x[3]['Production'] for x in sources if x[3]['Production'] is not None),None)}
except Exception as exc:st.error(str(exc));st.stop()
r['Kategori']=r['Category RM'].fillna('Tidak diketahui'); r.loc[r.Description.astype(str).str.startswith('Colorant',na=False),'Kategori']='Colorant'
a,b1,c,e,g=st.columns(5)
plant=a.selectbox('Plant',['Semua']+sorted(r.plant.unique())); years=sorted(r['Analysis Year'].dropna().astype(int).unique(),reverse=True)
year=b1.selectbox('Tahun',['Semua']+years,index=1 if years else 0); month=c.selectbox('Periode',['Satu tahun penuh']+MONTHS)
if year!='Semua':r=r[r['Analysis Year'].eq(year)]
if month!='Satu tahun penuh':r=r[r['Analysis Month'].eq(MONTHS.index(month)+1)]
day=None
hour=None
if month!='Satu tahun penuh' and year=='Semua':st.info('Pilih tahun tertentu untuk membuka pilihan tanggal dan 24 jam.')
if month!='Satu tahun penuh' and year!='Semua':
    import calendar
    days=calendar.monthrange(year,MONTHS.index(month)+1)[1]
    choice=st.selectbox('Tanggal analisis',['Semua tanggal']+list(range(1,days+1)))
    if choice!='Semua tanggal':
        day=choice; r=r[r['Start Date'].dt.day.eq(day)]
        mode=st.radio('Mode analisis tanggal',['Harian (24 jam)','Per Jam'],horizontal=True)
        if mode=='Per Jam':
            hour=st.selectbox('Pilih jam analisis',list(range(24)),format_func=lambda h:f'{h:02d}:00 - {h:02d}:59')
            r=r[r['Analysis Hour'].eq(hour)]
if plant!='Semua':r=r[r.plant.eq(plant)]
locations=sorted(r.Production.unique())
production=st.multiselect('Production Name / Tempat produksi (kosong = semua)',locations,help='Ijen, Semeru, Merapi, Tengger atau nama lokasi lain yang tercatat pada dataset.')
if m.get('Production') is None: st.info('Kolom tempat produksi belum tersedia. Pilih kolom yang sesuai pada pemetaan opsional, lalu START ANALYSIS.')
if production:r=r[r.Production.isin(production)]
cat=e.selectbox('Kategori',['Semua']+sorted(r.Kategori.unique()))
if cat!='Semua':r=r[r.Kategori.eq(cat)]
prod=g.selectbox('Produk',['Semua']+sorted(r.Description.dropna().unique()))
if prod!='Semua':r=r[r.Description.eq(prod)]
d=d[d.key.isin(r.key)].copy();
if r.empty:st.warning('Tidak ada data pada filter ini.');st.stop()
from periods import analysis_axis
r,d,axis=analysis_axis(r,d,year,month,MONTHS,day,hour)
st.caption('Resolusi tren: '+axis)
if axis=='Hourly':st.caption(f"Inspeksi tanpa jam valid: {r['Analysis Period'].isna().sum()} (tidak masuk grafik per jam). Jam menggunakan waktu mulai inspeksi.")
if d['Plant Mapping Conflict'].any():st.warning('Plant sumber berbeda dari wilayah produksi pada sebagian baris; mapping wilayah digunakan. Lihat Plant Original pada detail.')
from rft import inspection_rft
r=inspection_rft(r,d,use_frequency)
n=len(r); counts=r.Status.value_counts(); accepted=counts.get('DITERIMA',0); cons=counts.get('KONSESI',0); rej=counts.get('DITOLAK',0)
for col,(label,val) in zip(st.columns(6),[('Inspeksi',n),('Diterima',accepted),('Konsesi',cons),('Ditolak',rej),('Concession rate',f'{cons/n:.2%}' if n else 'N/A'),('Legacy inspection RFT',f'{r["RFT Flag"].mean():.1%}' if r['RFT Flag'].notna().any() else 'N/A')]):col.metric(label,val)
st.caption(f'{len(d):,} baris pengujian • RFT menggunakan first pass atau Frekuensi jika dikonfirmasi. Status tidak dikenal: {n-accepted-cons-rej}.')
from chart_download import Charts
charts=Charts()
selected_trend=None
if workspace=='Data Analytics':
    t1,t2,t3,t4=st.tabs(['Overview','Inspection Data','Parameter Trend','Concession Analysis'])
    with t1:
        m=r.groupby('Analysis Period').Status.value_counts().unstack(fill_value=0).reindex(columns=['DITERIMA','KONSESI','DITOLAK','UNKNOWN'],fill_value=0).reindex(r.attrs['period_grid'],fill_value=0)
        charts.plot(px.bar(m,barmode='stack',title='Status inspeksi - '+axis),use_container_width=True)
        totals=r.groupby('Analysis Period').size().reindex(r.attrs['period_grid'],fill_value=0).replace(0,float('nan')); rates=m[['DITERIMA','KONSESI','DITOLAK']].div(totals,axis=0)*100
        charts.plot(px.line(rates,markers=True,title='Quality rates - '+axis),use_container_width=True)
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
    
rft_tables={}; extra_tables={}
if workspace=='RFT Analytics':
    from rft_workspace import render
    rft_tables=render(r,d,charts,use_frequency)
elif workspace=='Data Analytics':
    from advanced import advanced
    advanced(r,d,limits,charts)
    from extra import render_extra
    extra_tables=render_extra(r,d,limits,charts)
    from production_month import render as render_monthly
    extra_tables.update(render_monthly(r,d,charts))
else:
    from statistical import render_statistics
    extra_tables=render_statistics(d,limits,charts)
from fast_export import fast_report
import hashlib
st.header('Download hasil analisis')
st.caption('File diunduh melalui browser ke folder Downloads atau lokasi yang dipilih. Klik ikon kamera pada setiap grafik untuk PNG.')
filters={'Workspace':workspace,'Plant':plant,'Production Location':', '.join(production) if production else 'Semua','QC Section':section,'Year':year,'Period':month,'Day':day if day is not None else 'Semua','Hour':f'{hour:02d}:00 - {hour:02d}:59' if hour is not None else 'Semua','Trend resolution':axis,'Category':cat,'Product':prod,'Source':source_names,'Separate file IDs':separate_ids,'Frequency confirmed':use_frequency,'Near limit %':st.session_state.get('near_margin',10)}
signature=hashlib.sha256((str(filters)+detail+mapping_signature+config+str([(k,len(v)) for k,v in rft_tables.items()])+''.join(fig.to_json() for _,fig in charts.items)).encode()).hexdigest()
if st.session_state.get('export_signature')!=signature:
    st.session_state.pop('qc_excel',None); st.session_state.pop('qc_zip',None)
if st.button('Siapkan Excel cepat'):
    with st.spinner('Menyiapkan Excel...'):
        try:
            st.session_state['qc_excel']=fast_report(r,d,limits,filters,selected_trend,{**rft_tables,**extra_tables},charts)
            st.session_state['export_signature']=signature
        except Exception as exc: st.error(f'Export gagal: {exc}')
if st.session_state.get('export_signature')==signature and 'qc_excel' in st.session_state:
    excel=st.session_state['qc_excel']
    st.download_button('Download Excel (.xlsx)',excel,'QC_Analytics.xlsx','application/vnd.openxmlformats-officedocument.spreadsheetml.sheet',on_click='ignore')
    if st.button('Siapkan ZIP grafik dan Excel'):
        st.session_state['qc_zip']=charts.archive(excel)
    if 'qc_zip' in st.session_state: st.download_button('Download semua (.zip)',st.session_state['qc_zip'],'QC_Analytics.zip','application/zip',on_click='ignore')
