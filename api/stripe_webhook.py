"""Stripe-signed, idempotent purchaser/license issuance and refund revocation."""
import json
import re
import secrets
import sys
from http.server import BaseHTTPRequestHandler
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from lib.fulfillment import (APIError, approved_product, db, enabled, env, read_body,
                             reply, stripe_signature)

class handler(BaseHTTPRequestHandler):
    def do_POST(self):
        try:
            raw = read_body(self, 256_000)
            if not stripe_signature(raw, self.headers.get('Stripe-Signature'), env('HA_STRIPE_WEBHOOK_SECRET')):
                raise APIError(400, 'Invalid webhook signature')
            event = json.loads(raw)
            if not isinstance(event, dict):
                raise APIError(400, 'Invalid event')
            event_type = event.get('type')
            obj = (event.get('data') or {}).get('object') or {}
            if event_type in ('charge.refunded', 'charge.dispute.created'):
                payment_intent = obj.get('payment_intent')
                if isinstance(payment_intent, str) and payment_intent.startswith('pi_'):
                    db('ha_store_orders', method='PATCH', query={
                        'stripe_payment_intent_id':'eq.'+payment_intent,
                        'status':'eq.paid'
                    }, body={'status':'refunded' if event_type=='charge.refunded' else 'revoked'})
            elif event_type in ('checkout.session.completed', 'checkout.session.async_payment_succeeded'):
                if obj.get('mode') != 'payment' or obj.get('payment_status') != 'paid':
                    reply(self, 200, {'received':True}); return
                if bool(obj.get('livemode')) and not enabled('HA_ALLOW_LIVE_PAYMENTS'):
                    raise APIError(503, 'Live payment fulfillment not enabled')
                sku = (obj.get('metadata') or {}).get('sku')
                buyer_id = (obj.get('metadata') or {}).get('buyer_id')
                session_id = obj.get('id')
                if not (isinstance(buyer_id,str) and re.fullmatch(r'[a-f0-9-]{36}',buyer_id)
                    and obj.get('client_reference_id') == buyer_id
                    and isinstance(session_id,str) and session_id.startswith('cs_')):
                    raise APIError(400, 'Invalid session identity')
                # A replayed, previously recorded session is harmless even if product availability changed.
                existing = db('ha_store_orders', query={
                    'stripe_session_id':'eq.'+session_id,'select':'id','limit':'1'
                })
                if existing:
                    reply(self, 200, {'received':True}); return
                product = approved_product(sku)
                if obj.get('currency') != 'usd' or obj.get('amount_total') != product['price_cents']:
                    raise APIError(400, 'Paid amount does not match approved product')
                payment_intent = obj.get('payment_intent')
                if not isinstance(payment_intent,str) or not payment_intent.startswith('pi_'):
                    raise APIError(400, 'Missing payment intent')
                order = {
                    'stripe_session_id': session_id,
                    'stripe_payment_intent_id': payment_intent,
                    'buyer_id': buyer_id,
                    'sku': sku,
                    'license_id': 'HA-'+secrets.token_hex(12).upper(),
                    'paid_amount_cents': product['price_cents'],
                    'currency': 'usd',
                    'status': 'paid',
                    'letter_path': product['approved_letter_path'],
                    'letter_sha256': product['approved_letter_sha256'],
                    'a4_path': product['approved_a4_path'],
                    'a4_sha256': product['approved_a4_sha256'],
                    'approval_evidence_ref': product['approval_evidence_ref']
                }
                db('ha_store_orders', method='POST',
                   query={'on_conflict':'stripe_session_id'}, body=order, upsert=True)
            reply(self, 200, {'received':True})
        except APIError as exc:
            reply(self, exc.status, {'error':exc.public_message})
        except (ValueError, json.JSONDecodeError):
            reply(self, 400, {'error':'Invalid event'})
        except Exception:
            reply(self, 503, {'error':'Webhook temporarily unavailable'})
