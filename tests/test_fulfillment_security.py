import hashlib
import hmac
import io
import os
import sys
import unittest
from datetime import datetime, timedelta, timezone
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from lib import fulfillment as f
from api.checkout import handler as Checkout
from api.download import handler as Download
from api.download_ticket import handler as Ticket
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
        sig = hmac.new(b'secret', b'1000.'+body, hashlib.sha256).hexdigest()
        header = 't=1000,v1='+sig
        self.assertTrue(f.stripe_signature(body, header, 'secret', now=1000))
        self.assertFalse(f.stripe_signature(body+b' ',header,'secret',now=1000))
        self.assertFalse(f.stripe_signature(body,header,'secret',now=1500))
        self.assertFalse(f.stripe_signature(body,header,'wrong',now=1000))
    def test_identifiers_and_paths(self):
        self.assertTrue(f.SKU.fullmatch('HA-V01-ADL'))
        self.assertTrue(f.SKU.fullmatch('HA-V10-JNR'))
        self.assertFalse(f.SKU.fullmatch('HA-V01-OTHER'))
        with self.assertRaises(f.APIError): f.approved_product('../../../oops')
        with self.assertRaises(f.APIError): f.storage_master('../../secret.pdf')
    def test_disabled_endpoints(self):
        with patch.dict(os.environ, {'HA_ENABLE_CHECKOUT':'0','HA_ENABLE_DOWNLOADS':'0'}):
            checkout=FakeHandler(Checkout, 'do_POST')
            download=FakeHandler(Download, 'do_GET')
            ticket=FakeHandler(Ticket, 'do_POST')
            self.assertEqual((checkout.code,download.code,ticket.code),(503,503,503))
    def test_unsigned_webhook_rejected(self):
        body=b'{"type":"checkout.session.completed"}'
        with patch.dict(os.environ,{'HA_STRIPE_WEBHOOK_SECRET':'secret'}):
            invalid=FakeHandler(Webhook,'do_POST',headers={'Content-Length':str(len(body)),'Stripe-Signature':'t=1000,v1=000'},body=body)
            self.assertEqual(invalid.code,400)
    def test_download_ticket_security(self):
        with patch.dict(os.environ,{'HA_DOWNLOAD_SIGNING_KEY':'a sufficiently long test key with entropy 1234567890'}):
            ticket=f.mint_download_ticket('user-1','order-1','HA-V01-ADL','digital_letter',now=1000)
            self.assertEqual(f.verify_download_ticket(ticket,'user-1',now=1001)['sku'],'HA-V01-ADL')
            with self.assertRaises(f.APIError): f.verify_download_ticket(ticket,'different-user',now=1001)
            with self.assertRaises(f.APIError): f.verify_download_ticket(ticket,'user-1',now=1300)
            with self.assertRaises(f.APIError): f.verify_download_ticket(ticket[:-1]+'a','user-1',now=1001)
            with self.assertRaises(f.APIError): f.mint_download_ticket('user-1','order-1','bad','digital_letter',now=1000)
    def test_rate_is_not_lifetime_limit(self):
        now=datetime.now(timezone.utc)
        order={'downloads': 997,'rate_window_downloads':0,'rate_window_started':(now-timedelta(hours=2)).isoformat()}
        compare, patch_values=f.rate_window_update(order,now=now)
        self.assertEqual(compare['downloads'],'eq.997')
        self.assertEqual(patch_values['downloads'],998)
        self.assertEqual(patch_values['rate_window_downloads'],1)
        self.assertEqual(patch_values['rate_window_started'],now.isoformat())
    def test_per_hour_rate_limit(self):
        now=datetime.now(timezone.utc)
        order={'downloads':10000,'rate_window_downloads':30,'rate_window_started':now.isoformat()}
        with self.assertRaises(f.APIError) as c:
            f.rate_window_update(order,now=now)
        self.assertEqual(c.exception.status,429)
        later=now+timedelta(hours=1,seconds=1)
        _, data=f.rate_window_update(order,now=later)
        self.assertEqual(data['rate_window_downloads'],1)
        self.assertEqual(data['downloads'],10001)
if __name__=='__main__': unittest.main()
