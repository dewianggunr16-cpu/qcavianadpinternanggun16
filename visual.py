import streamlit as st

WORKSPACES = {'RFT Analytics':('01','Right First Time','RFT, P-Chart, Pareto dan performa produksi','#087F70'),'Data Analytics':('02','Quality Performance','KPI, tren parameter, konsesi dan risiko','#2563A6'),'Minitab-style Analytics':('03','Statistical Analysis','SPC, capability dan uji statistik','#7254B3'),'Retain Analytics':('04','Sample Management','Registrasi, pencarian rak dan tren retain','#B56B20')}

def style():
    st.markdown('''<style>
    .stApp {background:#f4f7fb;}
    [data-testid="stSidebar"] {background:#142d43;}
    [data-testid="stSidebar"] [data-testid="stMarkdownContainer"], [data-testid="stSidebar"] label, [data-testid="stSidebar"] h2 {color:#f1f5f9;}
    [data-testid="stSidebar"] [data-baseweb="select"] {color:#142d43;}
    .block-container {padding-top:2rem;max-width:1600px;}
    .qc-hero {background:linear-gradient(115deg,#142d43,#174e61,#087f70);color:white;padding:26px 30px;border-radius:18px;margin-bottom:22px;}
    .qc-hero h1 {color:white;font-size:30px;margin:0;padding:0;}
    .qc-hero p {color:#d9eef1;margin:8px 0 0;}
    .qc-card {background:white;border:1px solid #dce5ee;border-top:5px solid var(--accent);border-radius:14px;padding:18px;min-height:150px;box-shadow:0 4px 14px #142d4309;}
    .qc-card small {color:var(--accent);font-weight:700;letter-spacing:1px;}
    .qc-card h3 {font-size:19px;padding:8px 0;color:#142d43;}
    .qc-card p {font-size:14px;color:#53677b;}
    [data-testid="stMetric"] {background:white;border:1px solid #dce5ee;border-radius:14px;padding:15px;box-shadow:0 3px 12px #142d4309;}
    [data-testid="stPlotlyChart"] {background:white;border:1px solid #dce5ee;border-radius:14px;padding:8px;}
    .stButton button,.stDownloadButton button {border-radius:9px;font-weight:600;}
    </style>''',unsafe_allow_html=True)

def navigate():
    style()
    st.sidebar.markdown('## QC INTELLIGENCE\nQuality Management · V5.3')
    if 'workspace_nav' not in st.session_state: st.session_state.workspace_nav='Dashboard'
    workspace=st.sidebar.radio('Workspace',['Dashboard',*WORKSPACES],key='workspace_nav')
    st.markdown('<div class="qc-hero"><h1>QC INTELLIGENCE <small>V5.3</small></h1><p>Integrated Quality Control Management System</p></div>',unsafe_allow_html=True)
    if workspace=='Dashboard':
        st.subheader('Pilih workspace analisis')
        st.caption('Empat modul terintegrasi. Pilih modul untuk memulai pengolahan atau registrasi retain.')
        for cols,items in [(st.columns(2),list(WORKSPACES.items())[:2]),(st.columns(2),list(WORKSPACES.items())[2:])]:
            for col,(name,(num,title,desc,color)) in zip(cols,items):
                with col:
                    st.markdown(f'<div class="qc-card" style="--accent:{color}"><small>WORKSPACE {num}</small><h3>{name}</h3><p>{title} · {desc}</p></div>',unsafe_allow_html=True)
                    st.button('Buka '+name,key='open_'+num,use_container_width=True,on_click=lambda n=name:st.session_state.update(workspace_nav=n))
        st.info('Data aktual dan KPI ditampilkan setelah upload makro dan START ANALYSIS, atau setelah membuka database retain.')
    else:
        st.caption('Dashboard / '+workspace)
    return workspace
