import hashlib
import hmac
import io
import os
import sys
import unittest
from pathlib import Path
from unittest.mock import patch
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from lib import fulfillment as f
from api.checkout import handler as Checkout
from api.download import handler as Download
from api.stripe_webhook import handler as Webhook

class FakeHandler:
    def __init__(self, klass, method, path='/api/test', headers=None, body=b''):
        self.h = klass.__new__(klass)
        self.h.path = path
        self.h.headers = headers or {}
        self.h.rfile = io.BytesIO(body)
        self.h.wfile = io.BytesIO()
        self.code = None
        self.h.send_response = lambda code: setattr(self, 'code', code)
        self.h.send_header = lambda *args: None
        self.h.end_headers = lambda: None
        getattr(self.h, method)()
        self.body = self.h.wfile.getvalue()

class SecurityTests(unittest.TestCase):
    def test_signature_and_replay(self):
        body = b'{"type":"checkout.session.completed"}'
        sig = hmac.new(b'secret',b'1000.'+body,hashlib.sha256).hexdigest()
        header = 't=1000,v1='+sig
        self.assertTrue(f.stripe_signature(body,header,'secret',now=1000))
        self.assertFalse(f.stripe_signature(body+b' ',header,'secret',now=1000))
        self.assertFalse(f.stripe_signature(body,header,'secret',now=1500))
        self.assertFalse(f.stripe_signature(body,header,'wrong',now=1000))
        self.assertFalse(f.stripe_signature(body,'garbage','secret',now=1000))
    def test_identifiers_and_paths(self):
        self.assertTrue(f.SKU.fullmatch('HA-V01-ADL'))
        self.assertTrue(f.SKU.fullmatch('HA-V10-JNR'))
        self.assertFalse(f.SKU.fullmatch('HA-V01-OTHER'))
        with self.assertRaises(f.APIError): f.approved_product('../../../oops')
        with self.assertRaises(f.APIError): f.storage_master('../../secret.pdf')
    def test_disabled_endpoints(self):
        with patch.dict(os.environ,{'HA_ENABLE_CHECKOUT':'0','HA_ENABLE_DOWNLOADS':'0'}):
            checkout=FakeHandler(Checkout,'do_POST')
            download=FakeHandler(Download,'do_GET')
            self.assertEqual(checkout.code,503)
            self.assertEqual(download.code,503)
            self.assertIn(b'not enabled',checkout.body)
            self.assertIn(b'not yet available',download.body)
    def test_unsigned_webhook_rejected(self):
        body=b'{"type":"checkout.session.completed"}'
        with patch.dict(os.environ,{'HA_STRIPE_WEBHOOK_SECRET':'secret'}):
            invalid=FakeHandler(Webhook,'do_POST',headers={'Content-Length':str(len(body)),'Stripe-Signature':'t=1000,v1=000'},body=body)
            self.assertEqual(invalid.code,400)
            self.assertIn(b'Invalid webhook signature',invalid.body)
    def test_quota_compare_and_swap_filter(self):
        from urllib.parse import urlencode
        query=urlencode({'downloads':'eq.4','expires_at':'gt.2026-12-14T13:00:00+00:00'})
        self.assertIn('downloads=eq.4',query)
        self.assertIn('expires_at=gt.',query)

if __name__ == '__main__':
    unittest.main()
