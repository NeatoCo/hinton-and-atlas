import hashlib
import io
import os
import sys
import unittest
from datetime import datetime, timezone
from pathlib import Path
from unittest.mock import patch
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from api import download
from lib.fulfillment import mint_download_ticket

USER='00000000-0000-0000-0000-000000000000'
ORDER='11111111-1111-1111-1111-111111111111'
SIGN_KEY='test signed-ticket key at least thirty two bytes'
MASTER=b'%PDF-1.4 synthetic only'

class FakeRequest:
    def __init__(self, ticket='ticket'):
        self.h=download.handler.__new__(download.handler)
        self.h.path='/api/download?ticket='+ticket
        self.h.headers={'Authorization':'Bearer synthetic'}
        self.h.wfile=io.BytesIO()
        self.code=None
        self.h.send_response=lambda value: setattr(self,'code',value)
        self.h.send_header=lambda *args: None
        self.h.end_headers=lambda: None
    def run(self):
        self.h.do_GET()
        return self.h.wfile.getvalue()

def fixture(*,count=1000,window_count=1):
    return {'id':ORDER,'downloads':count,
       'rate_window_downloads':window_count,
       'rate_window_started':datetime.now(timezone.utc).isoformat(),
       'letter_path':'approved/sample.pdf',
       'letter_sha256':hashlib.sha256(MASTER).hexdigest(),
       'license_id':'HA-'+'A'*24,
       'approval_evidence_ref':'SYNTHETIC FIXTURE ONLY'}

class DownloadTests(unittest.TestCase):
    def test_unlimited_lifetime_access_and_atomic_rate(self):
        order=fixture(count=100000)
        def fake_db(table, **args):
            if args.get('method','GET')=='GET':
                self.assertEqual(args['query']['id'],'eq.'+ORDER)
                self.assertEqual(args['query']['status'],'eq.paid')
                return [order]
            self.assertEqual(args['query']['downloads'],'eq.100000')
            self.assertEqual(args['body']['downloads'],100001)
            self.assertEqual(args['body']['rate_window_downloads'],2)
            return [{'id':ORDER}]
        with patch.dict(os.environ,{'HA_ENABLE_DOWNLOADS':'1'}), \
             patch.object(download,'verified_user',return_value={'id':USER}), \
             patch.object(download,'verify_download_ticket',return_value={'sku':'HA-V01-ADL','fmt':'digital_letter','oid':ORDER}), \
             patch.object(download,'db',side_effect=fake_db), \
             patch.object(download,'storage_master',return_value=MASTER), \
             patch.object(download,'license_pdf',return_value=b'licensed synthetic'):
            req=FakeRequest()
            self.assertEqual(req.run(),b'licensed synthetic')
            self.assertEqual(req.code,200)
    def test_concurrent_conflict_never_issues_pdf(self):
        order=fixture()
        with patch.dict(os.environ,{'HA_ENABLE_DOWNLOADS':'1'}), \
             patch.object(download,'verified_user',return_value={'id':USER}), \
             patch.object(download,'verify_download_ticket',return_value={'sku':'HA-V01-ADL','fmt':'digital_letter','oid':ORDER}), \
             patch.object(download,'db',side_effect=lambda *a,**kw: [order] if kw.get('method','GET')=='GET' else []), \
             patch.object(download,'storage_master',return_value=MASTER), \
             patch.object(download,'license_pdf',return_value=b'licensed synthetic'):
            req=FakeRequest()
            self.assertIn(b'Download state changed',req.run())
            self.assertEqual(req.code,409)
    def test_revoked_purchase_cannot_download(self):
        with patch.dict(os.environ,{'HA_ENABLE_DOWNLOADS':'1'}), \
             patch.object(download,'verified_user',return_value={'id':USER}), \
             patch.object(download,'verify_download_ticket',return_value={'sku':'HA-V01-ADL','fmt':'digital_letter','oid':ORDER}), \
             patch.object(download,'db',return_value=[]), \
             patch.object(download,'storage_master') as storage:
            req=FakeRequest()
            self.assertEqual(req.code, None)
            self.assertIn(b'No eligible purchase',req.run())
            self.assertEqual(req.code,403)
            storage.assert_not_called()
if __name__=='__main__': unittest.main()
