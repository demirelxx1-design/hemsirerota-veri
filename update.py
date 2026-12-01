"""Public-source-only feed. No account/clinical/personal data. Fail closed on unknown formats."""
import json, re, hashlib, datetime, tempfile, subprocess, urllib.request, urllib.parse, pathlib, unicodedata
from html.parser import HTMLParser
ROOT=pathlib.Path(__file__).resolve().parent
FEED=ROOT/'public/feed.json'
STATE=ROOT/'public/status.json'
SOURCES={'ÖSYM':'https://www.osym.gov.tr/','ÖSYM KPSS':'https://www.osym.gov.tr/SinavGrubu/Index/3','ÖSYM sayısal bilgiler':'https://www.osym.gov.tr/SinavGrubu/Menu/341','YHGM':'https://yhgm.saglik.gov.tr/','TÜİK':'https://veriportali.tuik.gov.tr/bulten/','BETAM':'https://betam.bahcesehir.edu.tr/','AtamaRehberi':'https://atamarehberi.com/atama-puanlari/hemsire/','Endeksa':'https://www.endeksa.com/','HEP-SEN':'https://hepsen.org.tr/'}
TCMB_CPI='https://www.tcmb.gov.tr/wps/wcm/connect/tr/tcmb%2Btr/main%2Bmenu/istatistikler/enflasyon%2Bverileri'
SOURCES['TCMB TÜFE']=TCMB_CPI
SOURCES['BETAM kira raporları']='https://betam.bahcesehir.edu.tr/kategori/ekonomik-arastirmalar/yayinlar/kiralik-konut-piyasasi-gorunumu/'
HOSTS={urllib.parse.urlsplit(s).hostname for s in SOURCES.values()}|{'dokuman.osym.gov.tr','osym.gov.tr','tcmb.gov.tr'}
BASELINE='2025/5'
SEED='https://www.osym.gov.tr/kpss20255-saglik-bakanliginin-sozlesmeli-saglik-personeli-pozisyonlarinin-yerlestirme-sonuclarina-iliskin-sayisal-bilgiler'
class Redirect(urllib.request.HTTPRedirectHandler):
 def redirect_request(self,req,fp,code,msg,headers,newurl):
  safe(newurl);return super().redirect_request(req,fp,code,msg,headers,newurl)
def safe(url):
 p=urllib.parse.urlsplit(url)
 if p.scheme!='https' or p.hostname not in HOSTS or p.username or p.password or p.port not in (None,443):raise ValueError('Kaynak izinli değil')
 return url
def fetch(url,limit=25_000_000):
 safe(url)
 req=urllib.request.Request(url,headers={'User-Agent':'HemsireRota-public-data/1.0','Accept':'text/html,application/pdf'})
 with urllib.request.build_opener(Redirect()).open(req,timeout=25) as r:
  safe(r.geturl()); b=r.read(limit+1)
  if not b or len(b)>limit:raise ValueError('Boş veya çok büyük dosya')
  return b
class Links(HTMLParser):
 def __init__(self):super().__init__();self.links=[];self.current=None
 def handle_starttag(self,tag,attrs):
  if tag=='a':self.current=[dict(attrs).get('href',''),'']
 def handle_data(self,t):
  if self.current:self.current[1]+=t
 def handle_endtag(self,tag):
  if tag=='a' and self.current:self.links.append(self.current);self.current=None
def norm(s):
 return ''.join(c for c in unicodedata.normalize('NFKD',s.casefold().replace('ı','i')) if not unicodedata.combining(c))
def links(raw,base):
 p=Links();p.feed(raw.decode('utf-8',errors='replace'));return [(urllib.parse.urljoin(base,h),norm(t+' '+h)) for h,t in p.links if h]
def period(s):
 m=re.search(r'KPSS\s*[-–]?\s*(20\d\d)\s*/\s*(\d+)',s,re.I)
 if not m:raise ValueError('Dönem başlığı okunamadı')
 return f'{m[1]}/{int(m[2])}'
def pk(p):return tuple(map(int,p.split('/')))
def candidate_period(value):
 # Official URLs use either KPSS-2026/2, kpss20262 or kpss-20262.
 m=re.search(r'kpss[\s-]*(20\d{2})[/\s-]*(\d{1,2})(?!\d)',norm(value))
 return f'{m[1]}/{int(m[2])}' if m else None
def is_new_candidate(url,label=''):
 p=candidate_period(label) or candidate_period(url)
 return p is None or pk(p)>pk(BASELINE)
def candidate_key(url):
 p=candidate_period(url)
 return (p is not None,pk(p) if p else (0,0),url)
def pdf_branch(label):
 label=norm(label)
 if 'ortaogretim' in label:return 'orta'
 if re.search(r'on[\s_-]*lisans',label):return None
 if 'lisans' in label:return 'lisans'
 return None
ROW=re.compile(r'^\s*(\d{9})\s+(.+?)\s{2,}HEMŞİRE\s+(\d+)\s+(\d+)\s+(\d+)\s+(\d{1,3},\d{5})\s+(\d{1,3},\d{5})\s*$')
CITIES='Adana,Adıyaman,Afyonkarahisar,Ağrı,Aksaray,Amasya,Ankara,Antalya,Ardahan,Artvin,Aydın,Balıkesir,Bartın,Batman,Bayburt,Bilecik,Bingöl,Bitlis,Bolu,Burdur,Bursa,Çanakkale,Çankırı,Çorum,Denizli,Diyarbakır,Düzce,Edirne,Elazığ,Erzincan,Erzurum,Eskişehir,Gaziantep,Giresun,Gümüşhane,Hakkari,Hatay,Iğdır,Isparta,İstanbul,İzmir,Kahramanmaraş,Karabük,Karaman,Kars,Kastamonu,Kayseri,Kırıkkale,Kırklareli,Kırşehir,Kilis,Kocaeli,Konya,Kütahya,Malatya,Manisa,Mardin,Mersin,Muğla,Muş,Nevşehir,Niğde,Ordu,Osmaniye,Rize,Sakarya,Samsun,Şanlıurfa,Siirt,Sinop,Sivas,Şırnak,Tekirdağ,Tokat,Trabzon,Tunceli,Uşak,Van,Yalova,Yozgat,Zonguldak'.split(',')
CITY={norm(c):c for c in CITIES}
def parse_pdf(raw,branch,url):
 if not raw.startswith(b'%PDF-'):raise ValueError('PDF değil')
 with tempfile.TemporaryDirectory() as t:
  p=pathlib.Path(t)/'x.pdf';p.write_bytes(raw); txt=subprocess.run(['pdftotext','-layout',str(p),'-'],capture_output=True,check=True,timeout=90).stdout.decode('utf8')
 p=period(txt[:2500]); head=norm(txt[:2500]); expected='lisans' if branch=='lisans' else 'ortaogretim'
 if expected not in head or (branch=='lisans' and 'on lisans' in head) or 'saglik bakanlig' not in head:raise ValueError('Öğrenim düzeyi veya kurum başlığı uyuşmuyor')
 out=[];seen=set()
 for page,body in enumerate(txt.split('\f'),1):
  for line in body.splitlines():
   if not re.search(r'\s{2,}HEMŞİRE\s+\d',line):continue
   m=ROW.fullmatch(line)
   if not m:raise ValueError('Hemşire satırı çözümlenemedi; elle kontrol gerekli')
   code,name,q,placed,vac,low,high=m.groups(); q,placed,vac=map(int,(q,placed,vac));low,high=(float(x.replace(',','.')) for x in (low,high)); parts=[x.strip() for x in name.split('/')]
   if len(parts)<3 or norm(parts[-2]) not in CITY or not (0<q==placed+vac and 0<=vac<=q and 0<low<=high<=100) or code in seen:raise ValueError('Satır bütünlüğü veya il hatası')
   seen.add(code);out.append({'code':code,'branch':branch,'period':p,'name':' / '.join(parts[:-2]),'city':CITY[norm(parts[-2])],'quota':q,'placed':placed,'vacant':vac,'min':low,'max':high,'url':url,'page':page})
 if not out:raise ValueError('Hemşire kaydı yok')
 # Cross-check every exact title occurrence; wrapped or scoreless rows must never silently vanish.
 if len(re.findall(r'\s{2,}HEMŞİRE\s{2,}',txt))!=len(out):raise ValueError('Unvan satırı sayısı uyuşmuyor')
 return p,out

def load(path,default):return json.loads(path.read_text()) if path.exists() else default
def save(path,v):
 s=json.dumps(v,ensure_ascii=False,indent=2)+'\n'; tmp=path.with_suffix('.tmp');tmp.write_text(s);tmp.replace(path)
MONTHS={norm(n):i for i,n in enumerate(['Ocak','Şubat','Mart','Nisan','Mayıs','Haziran','Temmuz','Ağustos','Eylül','Ekim','Kasım','Aralık'],1)}
CPI_SEED='https://veriportali.tuik.gov.tr/tr/press/58291'
class Text(HTMLParser):
 def __init__(self):super().__init__();self.parts=[];self.skip=0
 def handle_starttag(self,tag,attrs):
  if tag in ('script','style'):self.skip+=1
 def handle_endtag(self,tag):
  if tag in ('script','style'):self.skip=max(0,self.skip-1)
 def handle_data(self,data):
  if not self.skip:self.parts.append(data)
def parse_cpi(raw,url):
 p=Text();p.feed(raw.decode('utf8',errors='replace'));t=' '.join(' '.join(p.parts).split());n=norm(t)
 title=re.search(r'tuketici fiyat endeksi\s*[,–-]\s*('+'|'.join(MONTHS)+r')\s+(20\d{2})',n)
 if not title:raise ValueError('TÜFE başlığı bulunamadı')
 # The official headline gives both exact national changes. Do not infer regional rents.
 m=re.search(r'tuketici fiyat endeksi\s*\(tufe\)\s*yillik\s*%\s*(-?\d{1,3},\d{2})\s*(?:artti|azaldi)\s*,?\s*aylik\s*%\s*(-?\d{1,3},\d{2})\s*(?:artti|azaldi)',n)
 if not m:raise ValueError('TÜFE başlık biçimi değişmiş')
 annual,monthly=(float(x.replace(',','.')) for x in m.groups())
 # Negative decreases are encoded by the accompanying Turkish verb even if no minus is printed.
 h=m.group(0); a,b=h.split('aylik',1); annual=-abs(annual) if 'azaldi' in a else annual;monthly=-abs(monthly) if 'azaldi' in b else monthly
 return {'period':f'{title[2]}-{MONTHS[title[1]]:02d}','annual':annual,'monthly':monthly,'url':url}

class TableRows(HTMLParser):
 def __init__(self):super().__init__();self.tables=[];self.table=None;self.row=None;self.cell=None
 def handle_starttag(self,tag,attrs):
  if tag=='table':self.table=[]
  elif tag=='tr' and self.table is not None:self.row=[]
  elif tag in ('td','th') and self.row is not None:self.cell=[]
 def handle_data(self,data):
  if self.cell is not None:self.cell.append(data)
 def handle_endtag(self,tag):
  if tag in ('td','th') and self.cell is not None and self.row is not None:self.row.append(' '.join(' '.join(self.cell).split()));self.cell=None
  elif tag=='tr' and self.row is not None and self.table is not None:self.table.append(self.row);self.row=None
  elif tag=='table' and self.table is not None:self.tables.append(self.table);self.table=None;self.row=None;self.cell=None
def parse_tcmb(raw,url=TCMB_CPI,today=None):
 parser=TableRows();parser.feed(raw.decode('utf8',errors='strict'));today=today or datetime.date.today();found={}
 for table in parser.tables:
  header=False
  for row in table:
   if len(row)!=3:continue
   h=[norm(c) for c in row]
   if ('ay' in h[0] and 'yil' in h[0] and 'tufe' in h[1] and 'yillik' in h[1] and 'tufe' in h[2] and 'aylik' in h[2]):header=True;continue
   if not header:continue
   d=re.fullmatch(r'(0[1-9]|1[0-2])\s*-\s*(20\d{2})',row[0])
   if d:found.setdefault(f'{d[2]}-{d[1]}',[]).append(row[1:])
 if not found:raise ValueError('TCMB TÜFE tablosu bulunamadı')
 period=max(found)
 if period>=today.strftime('%Y-%m'):raise ValueError('Geçersiz TÜFE dönemi')
 parsed=[]
 for row in found[period]:
  values=[x.strip().replace('−','-').replace('\u00a0',' ').strip('%').strip() for x in row]
  if not all(re.fullmatch(r'[+-]?\d{1,4}(?:[.,]\d{1,4})?',x) for x in values):raise ValueError('TCMB son ay oran biçimi değişmiş')
  annual,monthly=[float(x.replace(',','.')) for x in values]
  if min(annual,monthly)<=-100 or max(annual,monthly)>999:raise ValueError('Geçersiz TÜFE oranı')
  parsed.append((annual,monthly))
 if len(set(parsed))!=1:raise ValueError('Çelişkili TCMB kaydı')
 annual,monthly=parsed[0]
 return {'period':period,'annual':annual,'monthly':monthly,'url':url,'source':'TÜİK (TCMB resmî tablosu)'}

def update_cpi(feed,status,raw=None,tcmb_raw=None):
 urls={CPI_SEED}; results=[]
 if raw:
  for u,l in links(raw,SOURCES['TÜİK']):
   if urllib.parse.urlsplit(u).hostname=='veriportali.tuik.gov.tr' and ('tuketici fiyat endeksi' in l or 'tuketici-fiyat-endeksi' in l) and ('/press/' in u or '/bulten/index' in u.lower()):urls.add(u)
 for u in sorted(urls)[:12]:
  try:
   v=parse_cpi(fetch(u,8_000_000),u)
   results.append(v)
  except Exception as e:status['candidates'].append({'url':u,'state':'cpi-review-required','error':str(e)[:180]})

 try:
  results.append(parse_tcmb(tcmb_raw if tcmb_raw is not None else fetch(TCMB_CPI,8_000_000)))
 except Exception as e:status['candidates'].append({'url':TCMB_CPI,'state':'cpi-review-required','error':str(e)[:180]})
 if not results:
  status['cpi']={'state':'review-required','reason':'Kaynaklardan doğrulanmış oran okunamadı'};return
 latest=max(v['period'] for v in results)
 current=[v for v in results if v['period']==latest]
 if len({(v['annual'],v['monthly']) for v in current})!=1:
  status['cpi']={'state':'review-required','reason':'Resmî kaynaklar arasında oran farkı'};return
 value=current[0]
 previous=feed.get('cpi',{})
 if latest>previous.get('period',''):feed['cpi']=value
 elif latest==previous.get('period') and (previous.get('annual'),previous.get('monthly'))!=(value['annual'],value['monthly']):
  status['cpi']={'state':'review-required','reason':'Aynı dönemde oran değişti; eski değer korundu'};return
 status['cpi']={'state':'verified','period':feed.get('cpi',value)['period'],'url':feed.get('cpi',value)['url']}

BETAM_SEED='https://betam.bahcesehir.edu.tr/2026/11/sahibindex-kiralik-konut-piyasasi-gorunumu-kasim-2026/'
def visible(raw):
 p=Text();p.feed(raw.decode('utf8',errors='strict'));return norm(' '.join(' '.join(p.parts).split())).replace('’',"'")
def parse_betam(raw,url,today=None):
 safe(url);today=today or datetime.date.today();t=visible(raw)
 title=re.search(r'kiralik konut piyasasi gorunumu\s*[:–-]?\s*('+'|'.join(MONTHS)+r')\s+(20\d{2})',t)
 if not title:raise ValueError('BETAM rapor başlığı bulunamadı')
 report_year=int(title[2]);report_month=MONTHS[title[1]]
 if not re.search(r'/'+str(report_year)+r'/'+f'{report_month:02d}'+r'/',urllib.parse.urlsplit(url).path):raise ValueError('BETAM başlığı ve adresi farklı')
 y,m=(report_year-1,12) if report_month==1 else (report_year,report_month-1)
 period=f'{y}-{m:02d}';report=f'{report_year}-{report_month:02d}'
 if report>today.strftime('%Y-%m') or period>=today.strftime('%Y-%m'):raise ValueError('Gelecek tarihli kira verisi')
 num=r'(\d{1,5}(?:[.,]\d{1,2})?)'
 pattern=r'(?:cari ortalama m\s*\^?\s*2\s*kira fiyati|ortalama kiralik konut ilan m\s*\^?\s*2\s*(?:cari )?fiyati)\s*(?:ulke|turkiye)\s+genelinde\s*'+num+r'\s*tl\s*,\s*istanbul[\' ]*da\s*'+num+r'\s*tl\s*,\s*ankara[\' ]*da\s*'+num+r'\s*tl\s*,\s*(?:ve\s+)?izmir[\' ]*de\s*(?:ise\s*)?'+num+r'\s*tl'
 matches=list(re.finditer(pattern,t))
 if len(matches)!=1:raise ValueError('BETAM dört bölge için tek bir TL/m² satırı bulunamadı')
 hit=matches[0];month=next(k for k,v in MONTHS.items() if v==m)
 if not re.search(r'\b'+month+r"(?:\s+ayi|[' ](?:de|da|te|ta))",t[max(0,hit.start()-800):hit.start()]):raise ValueError('Kira referans ayı doğrulanamadı')
 values=[float(x.replace(',','.')) for x in hit.groups()]
 if any(not 0<x<=100000 for x in values):raise ValueError('Geçersiz kira oranı')
 return {'period':period,'reportPeriod':report,'unit':'TRY/m2','sqm':dict(zip(['Türkiye','İstanbul','Ankara','İzmir'],values)),'url':url,'source':'BETAM / sahibindex'}
def update_betam(feed,status,raw=None):
 urls={BETAM_SEED}
 if raw:
  for u,label in links(raw,SOURCES['BETAM kira raporları']):
   if urllib.parse.urlsplit(u).hostname=='betam.bahcesehir.edu.tr' and re.search(r'/20\d{2}/(?:0[1-9]|1[0-2])/',u) and 'kiralik-konut-piyasasi-gorunumu' in u:urls.add(u)
 results=[]
 for u in sorted(urls,reverse=True)[:6]:
  try:
   try:raw_report=fetch(u,8_000_000)
   except (OSError,TimeoutError):raw_report=fetch(u,8_000_000)
   results.append(parse_betam(raw_report,u))
  except Exception as e:status['candidates'].append({'url':u,'state':'rent-review-required','error':str(e)[:180]})
 if not results:
  status['rent']={'state':'review-required','reason':'BETAM fiyatları okunamadı; eski değerler korundu'};return
 latest=max(x['period'] for x in results);group=[x for x in results if x['period']==latest]
 if len({json.dumps(x['sqm'],sort_keys=True) for x in group})!=1:
  status['rent']={'state':'review-required','reason':'Aynı dönem fiyatları çelişkili'};return
 v=group[0];old=feed.get('betam',{})
 if latest>old.get('period',''):feed['betam']=v
 elif latest==old.get('period') and old.get('sqm')!=v['sqm']:
  status['rent']={'state':'review-required','reason':'Aynı dönem fiyatları değişti; eski değerler korundu'};return
 status['rent']={'state':'verified','period':feed.get('betam',v)['period'],'coverage':['Türkiye','İstanbul','Ankara','İzmir'],'otherSources':'monitor-only'}

def run():
 feed=load(FEED,{'schema':1,'periods':[]}); old=load(STATE,{}); status={'checked':datetime.datetime.now(datetime.timezone.utc).isoformat(),'sources':{},'candidates':[]}; candidates=set(); pages={}; tuik_raw=None;tcmb_raw=None;betam_raw=None
 for name,url in SOURCES.items():
  try:
   raw=fetch(url,8_000_000); h=hashlib.sha256(raw).hexdigest();prev=old.get('sources',{}).get(name,{}).get('sha256');status['sources'][name]={'url':url,'sha256':h,'state':'changed' if prev and prev!=h else 'unchanged' if prev else 'baseline'}
   if name=='TÜİK':tuik_raw=raw
   if name=='TCMB TÜFE':tcmb_raw=raw
   if name=='BETAM kira raporları':betam_raw=raw
   if name.startswith('ÖSYM'):
    for link,label in links(raw,url):
     if 'kpss' in label and 'saglik' in label and 'yerlestirme' in label and ('sonuc' in label or 'sayisal' in label) and urllib.parse.urlsplit(link).hostname in {'www.osym.gov.tr','osym.gov.tr'} and is_new_candidate(link,label):candidates.add(link)
  except Exception as e:status['sources'][name]={**old.get('sources',{}).get(name,{}),'url':url,'state':'unreachable','error':str(e)[:180]}
 for url in sorted(candidates,key=candidate_key,reverse=True)[:35]:
  try:
   raw=fetch(url,8_000_000); a=links(raw,url); pdfs={}
   for link,label in a:
    if urllib.parse.urlsplit(link).hostname=='dokuman.osym.gov.tr' and '.pdf' in link.lower() and ('minmax' in label or 'en kucuk' in label):
     b=pdf_branch(label)
     if b:pdfs[b]=link
    elif 'sayisal bilgi' in label and 'saglik' in label and urllib.parse.urlsplit(link).hostname in {'www.osym.gov.tr','osym.gov.tr'} and is_new_candidate(link,label):pages[link]=True
   if len(pdfs)==2:pages[url]=pdfs
  except Exception as e:status['candidates'].append({'url':url,'state':'unreachable','error':str(e)[:180]})
 for url,v in list(pages.items()):
  if v is True:
   try:
    a=links(fetch(url,8_000_000),url); v={}
    for link,label in a:
     if urllib.parse.urlsplit(link).hostname=='dokuman.osym.gov.tr' and '.pdf' in link.lower() and ('minmax' in label or 'en kucuk' in label):
      b=pdf_branch(label)
      if b:v[b]=link
   except Exception:continue
  if len(v)!=2:continue
  try:
   # Skip historic periods already shipped in APK, and existing feed periods.
   if not is_new_candidate(url) or any(x['page']==url for x in feed['periods']):continue
   p1,r1=parse_pdf(fetch(v['lisans']),'lisans',v['lisans']);p2,r2=parse_pdf(fetch(v['orta']),'orta',v['orta'])
   if p1!=p2 or (candidate_period(url) and candidate_period(url)!=p1):raise ValueError('PDF dönemleri farklı')
   if pk(p1)<=pk(BASELINE) or any(x['period']==p1 for x in feed['periods']):continue
   feed['periods'].append({'period':p1,'page':url,'rows':r1+r2,'counts':{'lisans':len(r1),'orta':len(r2)},'quotas':{'lisans':sum(r['quota'] for r in r1),'orta':sum(r['quota'] for r in r2)}});status['candidates'].append({'url':url,'state':'published','period':p1})
  except Exception as e:status['candidates'].append({'url':url,'state':'review-required','error':str(e)[:180]})
 status['osym']={'state':'checked','new_candidate_pages':len(candidates),'paired_pages':sum(isinstance(v,dict) and len(v)==2 for v in pages.values()),'baseline':BASELINE};update_cpi(feed,status,tuik_raw,tcmb_raw);update_betam(feed,status,betam_raw);feed['periods'].sort(key=lambda x:pk(x['period']));save(FEED,feed);save(STATE,status)
 print(json.dumps(status,ensure_ascii=False,indent=2))
if __name__=='__main__':run()
