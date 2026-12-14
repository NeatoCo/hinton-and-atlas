import hashlib
import io
import os
import sys
import unittest
from pathlib import Path
from unittest.mock import patch
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from api import download

class FakeRequest:
    def __init__(self):
        self.handler = download.handler.__new__(download.handler)
        h = self.handler
        h.path = '/api/download?sku=HA-V01-ADL&format=digital_letter'
        h.headers = {'Authorization':'Bearer synthetic'}
        h.wfile = io.BytesIO()
        self.code = None
        h.send_response = lambda status: setattr(self,'code',status)
        h.send_header = lambda *args: None
        h.end_headers = lambda: None
    def run(self):
        self.handler.do_GET()
        return self.handler.wfile.getvalue()

class DownloadTests(unittest.TestCase):
    def test_valid_download_claims_only_one_quota_slot(self):
        master=b'%PDF-1.4 synthetic only'
        order={'id':'test','downloads':4,'letter_path':'approved/sample.pdf',
               'letter_sha256':hashlib.sha256(master).hexdigest(),
               'license_id':'HA-'+'A'*24,'approval_evidence_ref':'TEST ONLY'}
        def fake_db(table, **args):
            if args.get('method','GET') == 'GET': return [order]
            self.assertEqual(args['query']['downloads'],'eq.4')
            self.assertEqual(args['body']['downloads'],5)
            return [{'id':'test'}]
        with patch.dict(os.environ, {'HA_ENABLE_DOWNLOADS':'1'}), \
             patch.object(download,'verified_user',return_value={'id':'00000000-0000-0000-0000-000000000000'}), \
             patch.object(download,'db',side_effect=fake_db), \
             patch.object(download,'storage_master',return_value=master), \
             patch.object(download,'license_pdf',return_value=b'licensed synthetic'):
            req=FakeRequest()
            self.assertEqual(req.run(),b'licensed synthetic')
            self.assertEqual(req.code,200)
    def test_concurrent_conflict_never_issues_pdf(self):
        master=b'%PDF-1.4 synthetic only'
        order={'id':'test','downloads':4,'letter_path':'approved/sample.pdf',
               'letter_sha256':hashlib.sha256(master).hexdigest(),
               'license_id':'HA-'+'A'*24,'approval_evidence_ref':'TEST ONLY'}
        with patch.dict(os.environ, {'HA_ENABLE_DOWNLOADS':'1'}), \
             patch.object(download,'verified_user',return_value={'id':'00000000-0000-0000-0000-000000000000'}), \
             patch.object(download,'db',side_effect=lambda *a,**kw: [order] if kw.get('method','GET')=='GET' else []), \
             patch.object(download,'storage_master',return_value=master), \
             patch.object(download,'license_pdf',return_value=b'licensed synthetic'):
            req=FakeRequest()
            self.assertIn(b'Download quota changed',req.run())
            self.assertEqual(req.code,409)
if __name__ == '__main__': unittest.main()
