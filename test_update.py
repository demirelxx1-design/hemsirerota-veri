import unittest,update,subprocess
from unittest.mock import patch
class Test(unittest.TestCase):
 def test_valid(self):
  text='KPSS-2026/5 Sağlık Bakanlığı (Lisans)\n305010101  T.C. SAĞLIK BAKANLIĞI ADANA ŞEHİR HASTANESİ / ADANA / TAŞRA  HEMŞİRE  2  2  0  80,12345  82,12345\n305010102  X / ADANA / TAŞRA  EBE  1  1  0  80,12345  80,12345\n'
  with patch('update.subprocess.run',return_value=subprocess.CompletedProcess([],0,text.encode(),b'')):
   p,r=update.parse_pdf(b'%PDF-test','lisans','https://dokuman.osym.gov.tr/test.pdf');self.assertEqual((p,len(r),r[0]['quota']),('2026/5',1,2))
  for bad in (text.replace('2  2  0','2  1  0'),text.replace('82,12345','79,00000'),text.replace('/ ADANA /','/ UNKNOWN /'),text.replace('82,12345','---')):
   with patch('update.subprocess.run',return_value=subprocess.CompletedProcess([],0,bad.encode(),b'')):
    with self.assertRaises(ValueError):update.parse_pdf(b'%PDF-test','lisans','https://dokuman.osym.gov.tr/test.pdf')
 def test_cpi(self):
  r=update.parse_cpi('<h1>Tüketici Fiyat Endeksi, Ekim 2026</h1><h2>Tüketici fiyat endeksi (TÜFE) yıllık %29,77 arttı, aylık %2,58 arttı</h2>'.encode(),'https://veriportali.tuik.gov.tr/tr/press/58291');self.assertEqual((r['period'],r['annual'],r['monthly']),('2026-10',29.77,2.58))
  with self.assertRaises(ValueError):update.parse_cpi(b'<h1>Other</h1>','https://veriportali.tuik.gov.tr/')
 def test_source(self):
  for u in ['http://www.osym.gov.tr','https://www.osym.gov.tr.evil.test','https://u@www.osym.gov.tr']:
   with self.assertRaises(ValueError):update.safe(u)
 def test_link(self):
  self.assertIn('ortaogretim',update.links('<a href="/x.pdf">ORTAÖĞRETİM</a>'.encode(),'https://www.osym.gov.tr')[0][1])
 def test_candidate_dates(self):
  for s in ['KPSS-2025/5','https://www.osym.gov.tr/kpss20245-saglik','kpss202110-saglik']:
   self.assertFalse(update.is_new_candidate(s))
  self.assertTrue(update.is_new_candidate('https://www.osym.gov.tr/kpss-20262-saglik'))
  self.assertEqual(update.candidate_period('KPSS-2026/10 Sağlık Bakanlığı'),'2026/10')
  self.assertIsNone(update.pdf_branch('minmax_onlisans.pdf'))
  self.assertIsNone(update.pdf_branch('ÖN LİSANS'))
  self.assertEqual(update.pdf_branch('minmax_ortaogretim.pdf'),'orta')
 def test_tcmb(self):
  html='<table><tr><th>Ay-Yıl</th><th>TÜFE (Yıllık % Değişim)</th><th>TÜFE (Aylık % Değişim)</th></tr><tr><td>09-2026</td><td>29.73</td><td>1.84</td></tr><tr><td>10-2026</td><td>29.77</td><td>2.58</td></tr></table>'
  today=update.datetime.date(2026,12,1)
  r=update.parse_tcmb(html.encode(),today=today)
  self.assertEqual((r['period'],r['annual'],r['monthly']),('2026-10',29.77,2.58))
  for bad in [html.replace('TÜFE (Yıllık','ÜFE (Yıllık'),html.replace('10-2026','12-2026'),html.replace('29.77','oops')]:
   with self.assertRaises(ValueError):update.parse_tcmb(bad.encode(),today=today)
 def test_betam(self):
  html='<h1>sahibindex Kiralık Konut Piyasası Görünümü: Kasım 2026</h1><p>Ekim ayında kiralar değişti. Cari ortalama m<sup>2</sup> kira fiyatı ülke genelinde 294 TL, İstanbul’da 460 TL, Ankara’da 292,3 TL, İzmir’de ise 327,3 TL’dir.</p>'
  today=update.datetime.date(2026,12,1)
  v=update.parse_betam(html.encode(),update.BETAM_SEED,today=today)
  self.assertEqual(v['period'],'2026-10');self.assertEqual(v['sqm'],{'Türkiye':294,'İstanbul':460,'Ankara':292.3,'İzmir':327.3})
  for bad in [html.replace('Ekim ayında','Eylül ayında'),html.replace('327,3 TL','327,3 yüzde'),html.replace('Kasım 2026','Ekim 2026')]:
   with self.assertRaises(ValueError):update.parse_betam(bad.encode(),update.BETAM_SEED,today=today)
 def test_preservation(self):
  feed={'schema':1,'periods':[{'period':'2026/2'}],'cpi':{'period':'2026-10','annual':29.77,'monthly':2.58,'url':update.TCMB_CPI},'betam':{'period':'2026-10','sqm':{'Türkiye':294}}}
  original=update.json.loads(update.json.dumps(feed));status={'candidates':[]}
  with patch('update.fetch',side_effect=OSError('offline')):
   update.update_cpi(feed,status);update.update_betam(feed,status)
  self.assertEqual(feed,original);self.assertEqual(status['cpi']['state'],'review-required');self.assertEqual(status['rent']['state'],'review-required')
if __name__=='__main__':unittest.main()
