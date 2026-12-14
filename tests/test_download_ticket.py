import io
import json
import os
import sys
import unittest
from pathlib import Path
from unittest.mock import patch
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from api import download_ticket
from lib.fulfillment import verify_download_ticket

USER='00000000-0000-0000-0000-000000000000'
ORDER='11111111-1111-1111-1111-111111111111'
SECRET='test secret that is at least thirty two bytes'

class FakeRequest:
    def __init__(self, *,body=None,origin='https://hintonandatlas.com'):
        if body is None: body={'sku':'HA-V01-ADL','format':'digital_letter'}
        self.h=download_ticket.handler.__new__(download_ticket.handler)
        raw=json.dumps(body).encode()
        self.h.headers={'Origin':origin,'Authorization':'Bearer fake-token','Content-Length':str(len(raw))}
        self.h.rfile=io.BytesIO(raw)
        self.h.wfile=io.BytesIO()
        self.code=None
        self.h.send_response=lambda value: setattr(self,'code',value)
        self.h.send_header=lambda *args: None
        self.h.end_headers=lambda: None
    def run(self):
        self.h.do_POST()
        return json.loads(self.h.wfile.getvalue())

class TicketTests(unittest.TestCase):
    def test_owned_book_gets_temporary_link(self):
        with patch.dict(os.environ,{'HA_ENABLE_DOWNLOADS':'1','HA_SITE_ORIGIN':'https://hintonandatlas.com','HA_DOWNLOAD_SIGNING_KEY':SECRET}), \
             patch.object(download_ticket,'verified_user',return_value={'id':USER}), \
             patch.object(download_ticket,'db',return_value=[{'id':ORDER}]) as db:
            req=FakeRequest()
            response=req.run()
            self.assertEqual(req.code,200)
            self.assertEqual(response['expires_in_seconds'],300)
            self.assertTrue(response['requires_authentication'])
            from urllib.parse import urlparse,parse_qs
            link=urlparse(response['url'])
            self.assertEqual(link.hostname,'hintonandatlas.com')
            claims=verify_download_ticket(parse_qs(link.query)['ticket'][0],USER)
            self.assertEqual(claims['oid'],ORDER)
            self.assertEqual(claims['fmt'],'digital_letter')
            self.assertEqual(db.call_args.kwargs['query']['status'],'eq.paid')
            self.assertNotIn('expires_at',db.call_args.kwargs['query'])
    def test_unowned_or_revoked_order_gets_no_link(self):
        with patch.dict(os.environ,{'HA_ENABLE_DOWNLOADS':'1','HA_SITE_ORIGIN':'https://hintonandatlas.com','HA_DOWNLOAD_SIGNING_KEY':SECRET}), \
             patch.object(download_ticket,'verified_user',return_value={'id':USER}), \
             patch.object(download_ticket,'db',return_value=[]):
            req=FakeRequest()
            self.assertEqual(req.run()['error'],'No eligible purchase')
            self.assertEqual(req.code,403)
    def test_wrong_origin_cannot_issue_link(self):
        with patch.dict(os.environ,{'HA_ENABLE_DOWNLOADS':'1','HA_SITE_ORIGIN':'https://hintonandatlas.com','HA_DOWNLOAD_SIGNING_KEY':SECRET}), \
             patch.object(download_ticket,'verified_user') as auth:
            req=FakeRequest(origin='https://malicious.example')
            req.run()
            self.assertEqual(req.code,403)
            auth.assert_not_called()
if __name__=='__main__': unittest.main()
