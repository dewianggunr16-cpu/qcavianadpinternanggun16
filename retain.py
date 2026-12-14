import uuid
import datetime as dt
import pandas as pd
import streamlit as st
import plotly.express as px
import io
FIELDS=['Retain ID','Sample Date','Test Date','Plant','Production','Product','Batch','SPK','Rack','Expiry Date','Parameter','Result','Ref Spec','Analyst','Notes']
def sheet():
    import gspread
    from google.oauth2.service_account import Credentials
    c=Credentials.from_service_account_info(dict(st.secrets['google_service_account']),scopes=['https://www.googleapis.com/auth/spreadsheets'])
    return gspread.authorize(c).open_by_key(st.secrets['retain']['spreadsheet_id']).worksheet(st.secrets['retain'].get('worksheet','Retain'))
def render_retain():
    st.header('Retain Analytics | Sample Tracking')
    try:
        ws=sheet(); rows=ws.get_all_values();
        if not rows: ws.append_row(FIELDS,value_input_option='RAW');rows=[FIELDS]
        if rows[0]!=FIELDS: raise ValueError('Worksheet header does not match template')
        data=pd.DataFrame(rows[1:],columns=FIELDS);st.success('Google Sheets connected')
    except Exception:
        ws=None;data=pd.DataFrame(st.session_state.get('retain_demo',[]),columns=FIELDS);st.warning('Google Sheets unavailable. Demo session only; download before closing. Configure secrets for persistent storage.')
    with st.form('retain_form',clear_on_submit=True):
        a,b,c=st.columns(3);plant=a.selectbox('Plant',['AAP','AAC','AAS','AAN','Other']);production=b.text_input('Production',placeholder='Produksi Ijen');product=c.text_input('Product');batch=a.text_input('Batch No');spk=b.text_input('SPK');rack=c.text_input('Rack / shelf');sample=a.date_input('Sample date');test=b.date_input('Test date');expiry=c.date_input('Expiry date',value=None);analyst=a.text_input('Analyst');notes=b.text_input('Notes')
        st.caption('One row per parameter. Enter multiple parameters in one sample.')
        tests=st.data_editor(pd.DataFrame({'Parameter':['SG','Visco','DE'],'Result':['','',''],'Ref Spec':['','','']}),num_rows='dynamic',key='retain_tests')
        if st.form_submit_button('SAVE RETAIN',type='primary'):
            valid=tests.fillna('').astype(str);valid=valid[(valid.Parameter.str.strip()!='')&(valid.Result.str.strip()!='')]
            if not all(x.strip() for x in [production,product,batch,rack]) or valid.empty or test<sample or (expiry and expiry<sample):st.error('Complete required fields, results and valid dates.')
            else:
                rid=str(uuid.uuid4()); new=[[rid,str(sample),str(test),plant,production,product,batch,spk,rack,str(expiry or ''),row['Parameter'],row['Result'],row['Ref Spec'],analyst,notes] for _,row in valid.iterrows()]
                try:
                    if ws is not None:ws.append_rows(new,value_input_option='RAW')
                    else:st.session_state['retain_demo']=st.session_state.get('retain_demo',[])+new
                    st.rerun()
                except Exception:st.error('Save failed. Check Google Sheets access before retrying.')
    if data.empty:st.info('No retain records yet.');return
    a,b,c=st.columns(3);plant=a.multiselect('Filter plant',sorted(data.Plant.unique()));prod=b.multiselect('Filter production',sorted(data.Production.unique()));product=c.multiselect('Filter product',sorted(data.Product.unique()));dates=pd.to_datetime(data['Sample Date'],errors='coerce');valid=dates.dropna();period=st.date_input('Sample date range',value=(valid.min().date(),valid.max().date()) if len(valid) else (dt.date.today(),dt.date.today()));search=st.text_input('Search batch / SPK / rack')
    for col,values in [('Plant',plant),('Production',prod),('Product',product)]:
        if values:data=data[data[col].isin(values)]
    if len(period)==2:data=data[dates.reindex(data.index).dt.date.between(*period)]
    if search:data=data[data[['Batch','SPK','Rack']].apply(lambda x:x.str.contains(search,case=False,regex=False)).any(axis=1)]
    samples=data.drop_duplicates('Retain ID');a,b,c=st.columns(3);a.metric('Retain samples',len(samples));b.metric('Parameter results',len(data));c.metric('Products',data.Product.nunique());st.dataframe(data,use_container_width=True)
    if not data.empty:
        p=st.selectbox('Compare parameter',sorted(data.Parameter.unique()));q=data[data.Parameter.eq(p)].copy();q['Actual']=pd.to_numeric(q.Result.str.replace(',','.',regex=False),errors='coerce');q['Test Date']=pd.to_datetime(q['Test Date'],errors='coerce');q=q.sort_values('Test Date');st.caption('Compare only equivalent methods and units.');st.plotly_chart(px.line(q,x='Test Date',y='Actual',color='Product',markers=True,title='Retain parameter trend'),use_container_width=True);st.plotly_chart(px.bar(samples.groupby('Rack').size().reset_index(name='Samples'),x='Rack',y='Samples',title='Samples by rack'),use_container_width=True)
    buf=io.BytesIO()
    with pd.ExcelWriter(buf,engine='openpyxl') as w:
        for name,frame in [('Retain Detail',data),('Samples',samples)]:
            frame=frame.copy();frame=frame.apply(lambda s:s.map(lambda v:"'"+v if isinstance(v,str) and v.startswith(('=','+','-','@')) else v));frame.to_excel(w,sheet_name=name,index=False)
    st.download_button('Download Retain Excel',buf.getvalue(),'Retain.xlsx',on_click='ignore')
