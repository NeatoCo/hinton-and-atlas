"""Authenticated private master download with license overlay and atomic quota."""
import hashlib
import sys
import tempfile
from http.server import BaseHTTPRequestHandler
from pathlib import Path
from urllib.parse import parse_qs, urlparse
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from lib.fulfillment import (APIError, SKU, db, enabled, reply, storage_master,
                             timestamp_utc, verified_user)
from scripts.render_proof import license_pdf

class handler(BaseHTTPRequestHandler):
    def do_GET(self):
        try:
            if not enabled('HA_ENABLE_DOWNLOADS'):
                raise APIError(503, 'Downloads are not yet available')
            user = verified_user(self.headers.get('Authorization'))
            qs = parse_qs(urlparse(self.path).query)
            sku = (qs.get('sku') or [None])[0]
            fmt = (qs.get('format') or [None])[0]
            if not isinstance(sku,str) or not SKU.fullmatch(sku) or fmt not in ('digital_letter','digital_a4'):
                raise APIError(400, 'Invalid edition')
            rows = db('ha_store_orders', query={
                'buyer_id':'eq.'+user['id'],'sku':'eq.'+sku,'status':'eq.paid',
                'expires_at':'gt.'+timestamp_utc(),
                'order':'paid_at.desc','limit':'1','select':'*'
            })
            if not rows:
                raise APIError(403, 'No eligible purchase')
            order = rows[0]
            old_count = order['downloads']
            if type(old_count) is not int or not 0 <= old_count < 5:
                raise APIError(403, 'Download limit reached')
            if fmt == 'digital_letter':
                path, expected_sha = order['letter_path'], order['letter_sha256']
            else:
                path, expected_sha = order['a4_path'], order['a4_sha256']
            master_bytes = storage_master(path)
            if hashlib.sha256(master_bytes).hexdigest() != expected_sha:
                raise APIError(503, 'Master verification failed')
            with tempfile.TemporaryDirectory(prefix='ha-license-') as directory:
                master = Path(directory)/'master.pdf'
                master.write_bytes(master_bytes)
                approval = {
                    'release_authorized':True,
                    'final_pdf_reviewed':True,
                    'footer_clearance_verified':True,
                    'format':fmt,
                    'approval_evidence':order['approval_evidence_ref'],
                    'sha256':expected_sha
                }
                pdf = license_pdf(master, approval, fmt, order['license_id'])
            # Compare-and-swap: exactly one concurrent attempt can claim each slot.
            changed = db('ha_store_orders', method='PATCH', query={
                'id':'eq.'+order['id'],
                'buyer_id':'eq.'+user['id'],
                'status':'eq.paid',
                'downloads':'eq.'+str(old_count),
                'expires_at':'gt.'+timestamp_utc(),
                'select':'id'
            }, body={'downloads':old_count+1})
            if len(changed) != 1:
                raise APIError(409, 'Download quota changed; retry')
            self.send_response(200)
            self.send_header('Content-Type', 'application/pdf')
            self.send_header('Content-Disposition', 'attachment; filename="hinton-atlas-'+sku.lower()+'-'+fmt+'.pdf"')
            self.send_header('Content-Length', str(len(pdf)))
            self.send_header('Cache-Control', 'private, no-store, max-age=0')
            self.send_header('X-Content-Type-Options', 'nosniff')
            self.end_headers()
            self.wfile.write(pdf)
        except APIError as exc:
            reply(self, exc.status, {'error':exc.public_message})
        except Exception:
            reply(self, 503, {'error':'Secure download temporarily unavailable'})
