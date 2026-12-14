"""Issue five-minute, purchaser-bound download links; no lifetime download cap."""
import json
import sys
from http.server import BaseHTTPRequestHandler
from pathlib import Path
from urllib.parse import quote
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from lib.fulfillment import (
    APIError, SKU, TICKET_TTL_SECONDS, db, enabled,
    mint_download_ticket, read_body, reply, site_origin, verified_user
)

class handler(BaseHTTPRequestHandler):
    def do_POST(self):
        try:
            if not enabled('HA_ENABLE_DOWNLOADS'):
                raise APIError(503, 'Downloads are not yet available')
            origin = site_origin()
            if self.headers.get('Origin') != origin:
                raise APIError(403, 'Unexpected request origin')
            user = verified_user(self.headers.get('Authorization'))
            payload = json.loads(read_body(self, 4096))
            if not isinstance(payload, dict) or set(payload) != {'sku', 'format'}:
                raise APIError(400, 'Expected book and format')
            sku, fmt = payload['sku'], payload['format']
            if not isinstance(sku, str) or not SKU.fullmatch(sku) or fmt not in ('digital_letter','digital_a4'):
                raise APIError(400, 'Invalid edition')
            orders = db('ha_store_orders', query={
                'buyer_id': 'eq.' + user['id'], 'sku': 'eq.' + sku,
                'status': 'eq.paid', 'order': 'paid_at.desc',
                'select': 'id', 'limit': '1'
            })
            if not orders:
                raise APIError(403, 'No eligible purchase')
            token = mint_download_ticket(user['id'], orders[0]['id'], sku, fmt)
            reply(self, 200, {
                'url': origin + '/api/download?ticket=' + quote(token, safe=''),
                'expires_in_seconds': TICKET_TTL_SECONDS,
                'requires_authentication': True
            })
        except (ValueError, TypeError):
            reply(self, 400, {'error': 'Invalid request'})
        except APIError as exc:
            reply(self, exc.status, {'error': exc.public_message})
        except Exception:
            reply(self, 503, {'error':'Download link temporarily unavailable'})
