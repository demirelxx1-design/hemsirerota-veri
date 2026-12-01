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
if __name__=='__main__':unittest.main()
