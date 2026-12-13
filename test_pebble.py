import importlib.util
import json
import tempfile
import threading
import unittest
import urllib.error
import urllib.request
from pathlib import Path
from unittest.mock import patch

source=Path(__file__).parent/'bot.py'
spec=importlib.util.spec_from_file_location('pebble_studio',source)
mod=importlib.util.module_from_spec(spec);spec.loader.exec_module(mod)

class PebbleTests(unittest.TestCase):
 @classmethod
 def setUpClass(cls):
  cls.temp=tempfile.TemporaryDirectory()
  mod.BASE_DIR=Path(cls.temp.name)
  mod.WORKSPACE=mod.BASE_DIR/'workspace'
  mod.DB_PATH=mod.BASE_DIR/'studio.sqlite3'
  mod.CONFIG_PATH=mod.BASE_DIR/'settings.json'
  mod.initialize(); mod.RUNTIME=mod.Runtime()
  cls.server=mod.ThreadingHTTPServer(('127.0.0.1',0),mod.Handler)
  cls.t=threading.Thread(target=cls.server.serve_forever,daemon=True);cls.t.start()
  cls.url='http://127.0.0.1:'+str(cls.server.server_address[1])
  cls.opener=urllib.request.build_opener(urllib.request.HTTPCookieProcessor())
 @classmethod
 def tearDownClass(cls):
  cls.server.shutdown();cls.server.server_close();cls.temp.cleanup()
 def open(self,path,body=None,token=False,origin=None,opener=None):
  headers={}
  if token:headers['X-Brigarde-Token']=mod.AUTH_TOKEN
  if origin:headers['Origin']=origin
  if body is not None:headers['Content-Type']='application/json'
  req=urllib.request.Request(self.url+path,headers=headers,data=json.dumps(body).encode() if body is not None else None)
  return (opener or self.opener).open(req,timeout=4)
 def test_01_login_required(self):
  self.assertIn('Anmeldung',self.open('/').read().decode())
  self.assertNotIn(mod.AUTH_TOKEN,self.open('/').read().decode())
  with self.assertRaises(urllib.error.HTTPError) as e:self.open('/api/stats',token=True)
  self.assertEqual(e.exception.code,403)
 def test_02_wrong_password_rejected(self):
  with self.assertRaises(urllib.error.HTTPError) as e:self.open('/api/login',{'password':'guess'})
  self.assertEqual(e.exception.code,401)
 def test_03_login_correct(self):
  password=mod.access_password()
  self.assertGreaterEqual(len(password),24)
  self.assertTrue(mod.BASE_DIR.joinpath('access_key.txt').exists())
  self.assertEqual(json.load(self.open('/api/login',{'password':password}))['ok'],True)
  self.assertIn('Brigarde AI Studio',self.open('/').read().decode())
  self.assertIn(mod.AUTH_TOKEN,self.open('/').read().decode())
  result=json.load(self.open('/api/stats',token=True))
  self.assertIn('memories',result)
 def test_04_origin_check(self):
  with self.assertRaises(urllib.error.HTTPError) as e:self.open('/api/stats',token=True,origin='https://evil.example')
  self.assertEqual(e.exception.code,403)
 def test_05_settings_no_key_disk(self):
  data={'provider':'openrouter','model':'openrouter/free','api_key':'sk-or-fake-test'}
  self.assertTrue(json.load(self.open('/api/settings',data,token=True))['has_key'])
  self.assertNotIn('sk-or-',mod.CONFIG_PATH.read_text())
 def test_06_syntax_only(self):
  mod.write_file('safe.py',"raise RuntimeError('SHOULD NOT EXECUTE')\n")
  self.assertEqual(mod.run_python('safe.py')['exit_code'],0)
  mod.write_file('bad.py','def broken(\n')
  self.assertEqual(mod.run_python('bad.py')['exit_code'],1)
 def test_07_knowledge_and_chat(self):
  mod.RUNTIME.change({'provider':'local','model':'test-local'})
  with patch.object(mod,'http_model',return_value={'content':'Hallo, schönes Projekt!'}):
   result=json.load(self.open('/api/chat',{'message':'Hi','request_id':'rtest2026pebble'},token=True))
  self.assertIn('Hallo',result['reply'])
  stage=json.load(self.open('/api/progress?id=rtest2026pebble',token=True))
  self.assertEqual(stage['stage'],'Abgeschlossen')
 def test_08_wrong_access_no_body_leak(self):
  other=urllib.request.build_opener(urllib.request.HTTPCookieProcessor())
  self.assertIn('Anmeldung',other.open(self.url+'/').read().decode())
  req=urllib.request.Request(self.url+'/api/backup',headers={'X-Brigarde-Token':mod.AUTH_TOKEN})
  with self.assertRaises(urllib.error.HTTPError) as e:other.open(req)
  self.assertEqual(e.exception.code,403)
 def test_09_logout(self):
  self.assertTrue(json.load(self.open('/api/logout',{},token=True))['ok'])
  with self.assertRaises(urllib.error.HTTPError):self.open('/api/stats',token=True)
 def test_10_host_config_env(self):
  with patch.dict(mod.os.environ,{'SERVER_PORT':'8913','BRIGARDE_HOST':'127.0.0.1'}):
   self.assertEqual(mod.hosting_config(),('127.0.0.1',8913))
 def test_11_main_page_status_ui(self):
  self.assertIn('ai-work-card',mod.HTML_PAGE)
  self.assertIn('/api/progress',mod.HTML_PAGE)
 def test_12_copy_key_single_use(self):
  pin=mod.issue_copy_key_pin()
  self.assertRegex(pin,r'^[0-9]{4}
  self.assertNotIn(mod.access_password(),page)
  self.assertEqual(json.load(self.open('/api/copy-key',{'pin':pin}))['key'],mod.access_password())
  with self.assertRaises(urllib.error.HTTPError) as expired:
   self.open('/api/copy-key',{'pin':pin})
  self.assertEqual(expired.exception.code,403)
 def test_13_copy_key_origin_and_timeout(self):
  pin=mod.issue_copy_key_pin()
  with self.assertRaises(urllib.error.HTTPError) as bad_origin:
   self.open('/api/copy-key',{'pin':pin},origin='https://evil.example')
  self.assertEqual(bad_origin.exception.code,403)
  mod.COPY_KEY_STATE['deadline']=0
  with self.assertRaises(urllib.error.HTTPError) as expired:
   self.open('/api/copy-key',{'pin':pin})
  self.assertEqual(expired.exception.code,403)


 def test_14_pin_global_attempt_limit(self):
  pin=mod.issue_copy_key_pin()
  self.assertEqual(len(pin),4)
  for _ in range(3):
   wrong='9999' if pin!='9999' else '8888'
   with self.assertRaises(urllib.error.HTTPError) as fail:
    self.open('/api/copy-key',{'pin':wrong})
   self.assertEqual(fail.exception.code,403)
  with self.assertRaises(urllib.error.HTTPError) as blocked:
   self.open('/api/copy-key',{'pin':pin})
  self.assertEqual(blocked.exception.code,403)

if __name__=='__main__':unittest.main(verbosity=2)
)
  self.assertEqual(mod.COPY_KEY_WINDOW_SECONDS,300)
  page=self.open('/copy-key').read().decode()
  self.assertIn('Schlüssel kopieren',page)
  self.assertNotIn(mod.access_password(),page)
  self.assertEqual(json.load(self.open('/api/copy-key',{'pin':pin}))['key'],mod.access_password())
  with self.assertRaises(urllib.error.HTTPError) as expired:
   self.open('/api/copy-key',{'pin':pin})
  self.assertEqual(expired.exception.code,403)
 def test_13_copy_key_origin_and_timeout(self):
  pin=mod.issue_copy_key_pin()
  with self.assertRaises(urllib.error.HTTPError) as bad_origin:
   self.open('/api/copy-key',{'pin':pin},origin='https://evil.example')
  self.assertEqual(bad_origin.exception.code,403)
  mod.COPY_KEY_STATE['deadline']=0
  with self.assertRaises(urllib.error.HTTPError) as expired:
   self.open('/api/copy-key',{'pin':pin})
  self.assertEqual(expired.exception.code,403)


if __name__=='__main__':unittest.main(verbosity=2)
)
  self.assertEqual(mod.COPY_KEY_WINDOW_SECONDS,300)
  page=self.open('/copy-key').read().decode()
  self.assertIn('Schlüssel kopieren',page)
  self.assertNotIn(mod.access_password(),page)
  self.assertEqual(json.load(self.open('/api/copy-key',{'pin':pin}))['key'],mod.access_password())
  with self.assertRaises(urllib.error.HTTPError) as expired:
   self.open('/api/copy-key',{'pin':pin})
  self.assertEqual(expired.exception.code,403)
 def test_13_copy_key_origin_and_timeout(self):
  pin=mod.issue_copy_key_pin()
  with self.assertRaises(urllib.error.HTTPError) as bad_origin:
   self.open('/api/copy-key',{'pin':pin},origin='https://evil.example')
  self.assertEqual(bad_origin.exception.code,403)
  mod.COPY_KEY_STATE['deadline']=0
  with self.assertRaises(urllib.error.HTTPError) as expired:
   self.open('/api/copy-key',{'pin':pin})
  self.assertEqual(expired.exception.code,403)


 def test_14_pin_global_attempt_limit(self):
  pin=mod.issue_copy_key_pin()
  self.assertEqual(len(pin),4)
  for _ in range(3):
   wrong='9999' if pin!='9999' else '8888'
   with self.assertRaises(urllib.error.HTTPError) as fail:
    self.open('/api/copy-key',{'pin':wrong})
   self.assertEqual(fail.exception.code,403)
  with self.assertRaises(urllib.error.HTTPError) as blocked:
   self.open('/api/copy-key',{'pin':pin})
  self.assertEqual(blocked.exception.code,403)

if __name__=='__main__':unittest.main(verbosity=2)
)
  self.assertEqual(mod.COPY_KEY_WINDOW_SECONDS,300)
  page=self.open('/copy-key').read().decode()
  self.assertIn('Schlüssel kopieren',page)
  self.assertNotIn(mod.access_password(),page)
  self.assertEqual(json.load(self.open('/api/copy-key',{'pin':pin}))['key'],mod.access_password())
  with self.assertRaises(urllib.error.HTTPError) as expired:
   self.open('/api/copy-key',{'pin':pin})
  self.assertEqual(expired.exception.code,403)
 def test_13_copy_key_origin_and_timeout(self):
  pin=mod.issue_copy_key_pin()
  with self.assertRaises(urllib.error.HTTPError) as bad_origin:
   self.open('/api/copy-key',{'pin':pin},origin='https://evil.example')
  self.assertEqual(bad_origin.exception.code,403)
  mod.COPY_KEY_STATE['deadline']=0
  with self.assertRaises(urllib.error.HTTPError) as expired:
   self.open('/api/copy-key',{'pin':pin})
  self.assertEqual(expired.exception.code,403)


if __name__=='__main__':unittest.main(verbosity=2)
