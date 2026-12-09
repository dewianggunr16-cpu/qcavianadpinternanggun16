import io, re, zipfile
import pandas as pd
import plotly.express as px
import plotly.io as pio
import streamlit as st

class Charts:
    def __init__(self): self.items=[]
    def plot(self,fig,**kwargs):
        title=str(fig.layout.title.text or 'QC Chart')
        name=f'{len(self.items)+1:02d}_'+re.sub(r'[^A-Za-z0-9_-]+','_',title).strip('_')[:100]
        self.items.append((name,fig))
        st.plotly_chart(fig,config={'displayModeBar':True,'toImageButtonOptions':{'format':'png','filename':name,'scale':2}},key='chart_'+name,**kwargs)
        st.download_button('Download grafik HTML',fig.to_html(full_html=True,include_plotlyjs='cdn').encode(),name+'.html','text/html',key='html_'+name)
    def line(self,data,title):
        self.plot(px.line(data,title=title,markers=True,labels={'index':'Inspection sequence','value':'Value','variable':'Series'}))
    def archive(self,excel):
        b=io.BytesIO()
        with zipfile.ZipFile(b,'w',zipfile.ZIP_DEFLATED) as z:
            z.writestr('QC_Analytics.xlsx',excel)
            z.writestr('charts/plotly.min.js',__import__('plotly.offline',fromlist=['get_plotlyjs']).get_plotlyjs())
            for name,fig in self.items:
                z.writestr('charts/'+name+'.html',fig.to_html(full_html=True,include_plotlyjs='directory'))
                z.writestr('chart_data/'+name+'.json',pio.to_json(fig))
            z.writestr('README.txt','Extract all files before opening HTML. PNG: open chart HTML and click camera icon. Excel charts are editable where included.\n')
        return b.getvalue()
