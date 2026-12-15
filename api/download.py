"""Buyer-authenticated PDF delivery using short-lived, signed access links.

One purchase allows unlimited *lifetime* re-downloads while the order is paid.
Excessive burst requests are throttled per order, never permanently capped.
"""
import hashlib
import sys
import tempfile
from http.server import BaseHTTPRequestHandler
from pathlib import Path
from urllib.parse import parse_qs, urlparse

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from lib.fulfillment import (
    APIError, db, enabled, rate_window_update, reply, storage_master,
    verified_user, verify_download_ticket
)
from scripts.render_proof import license_pdf

class handler(BaseHTTPRequestHandler):
    def do_GET(self):
        try:
            if not enabled('HA_ENABLE_DOWNLOADS'):
                raise APIError(503, 'Downloads are not yet available')
            user = verified_user(self.headers.get('Authorization'))
            ticket = (parse_qs(urlparse(self.path).query).get('ticket') or [None])[0]
            payload = verify_download_ticket(ticket, user['id'])
            sku, fmt = payload['sku'], payload['fmt']
            rows = db('ha_store_orders', query={
                'id': 'eq.' + payload['oid'],
                'buyer_id': 'eq.' + user['id'],
                'sku': 'eq.' + sku,
                'status': 'eq.paid',
                'limit': '1', 'select': '*'
            })
            if not rows:
                raise APIError(403, 'No eligible purchase')
            order = rows[0]
            compare, update = rate_window_update(order)
            path_key = 'letter' if fmt == 'digital_letter' else 'a4'
            master_path = order[path_key + '_path']
            expected_sha = order[path_key + '_sha256']
            master_bytes = storage_master(master_path)
            if hashlib.sha256(master_bytes).hexdigest() != expected_sha:
                raise APIError(503, 'Master verification failed')
            # Compare-and-swap enforces a renewable 30-per-hour abuse guard.
            # The lifetime counter is for analytics and is never a cap.
            changed = db('ha_store_orders', method='PATCH', query={
                'id': 'eq.' + order['id'],
                'buyer_id': 'eq.' + user['id'],
                'status': 'eq.paid', 'select': 'id',
                **compare
            }, body=update)
            if len(changed) != 1:
                raise APIError(409, 'Download state changed; retry')
            with tempfile.TemporaryDirectory(prefix='ha-license-') as directory:
                master = Path(directory) / 'master.pdf'
                master.write_bytes(master_bytes)
                approval = {
                    'release_authorized': True,
                    'final_pdf_reviewed': True,
                    'footer_clearance_verified': True,
                    'format': fmt,
                    'approval_evidence': order['approval_evidence_ref'],
                    'sha256': expected_sha
                }
                pdf = license_pdf(master, approval, fmt, order['license_id'])
            self.send_response(200)
            self.send_header('Content-Type', 'application/pdf')
            self.send_header('Content-Disposition',
                             'attachment; filename="hinton-atlas-' + sku.lower() + '-' + fmt + '.pdf"')
            self.send_header('Content-Length', str(len(pdf)))
            self.send_header('Cache-Control', 'private, no-store, max-age=0')
            self.send_header('X-Content-Type-Options', 'nosniff')
            self.send_header('Referrer-Policy', 'no-referrer')
            self.end_headers()
            self.wfile.write(pdf)
        except APIError as exc:
            reply(self, exc.status, {'error': exc.public_message})
        except Exception:
            reply(self, 503, {'error': 'Secure download temporarily unavailable'})
