"""Disabled-by-default Stripe Checkout for independently approved PDFs only."""
import json
import secrets
import sys
from http.server import BaseHTTPRequestHandler
from pathlib import Path
from urllib.parse import urlencode
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from lib.fulfillment import (APIError, approved_product, enabled, env, read_body,
                             reply, request_json, site_origin, verified_user)

class handler(BaseHTTPRequestHandler):
    def do_POST(self):
        try:
            if not enabled('HA_ENABLE_CHECKOUT'):
                raise APIError(503, 'Purchases are not enabled yet')
            origin = site_origin()
            if self.headers.get('Origin') != origin:
                raise APIError(403, 'Unexpected request origin')
            user = verified_user(self.headers.get('Authorization'))
            if not user.get('email_confirmed_at') or not user.get('email'):
                raise APIError(403, 'Verify your email before purchasing')
            payload = json.loads(read_body(self, 4096))
            if not isinstance(payload, dict) or set(payload) != {'sku'}:
                raise APIError(400, 'Expected a book SKU')
            product = approved_product(payload['sku'])
            key = env('HA_STRIPE_SECRET_KEY')
            if not key.startswith('sk_test_') and not enabled('HA_ALLOW_LIVE_PAYMENTS'):
                raise APIError(503, 'Live payments are not enabled')
            form = {
                'mode': 'payment',
                'payment_method_types[0]': 'card',
                'client_reference_id': user['id'],
                'customer_email': user['email'],
                'metadata[sku]': product['sku'],
                'metadata[buyer_id]': user['id'],
                'line_items[0][quantity]': '1',
                'line_items[0][price_data][currency]': 'usd',
                'line_items[0][price_data][unit_amount]': str(product['price_cents']),
                'line_items[0][price_data][product_data][name]': product['title'],
                'success_url': origin + '/order-complete?session_id={CHECKOUT_SESSION_ID}',
                'cancel_url': origin + '/books/' + product['sku'].lower() + '/'
            }
            result = request_json('https://api.stripe.com/v1/checkout/sessions',
                method='POST', data=urlencode(form).encode(), headers={
                    'Authorization': 'Bearer ' + key,
                    'Content-Type': 'application/x-www-form-urlencoded',
                    'Idempotency-Key': 'ha-checkout-'+secrets.token_hex(16)
                })
            if not isinstance(result, dict) or not result.get('url', '').startswith('https://checkout.stripe.com/'):
                raise APIError(503, 'Checkout is unavailable')
            reply(self, 200, {'url': result['url']})
        except (ValueError, json.JSONDecodeError):
            reply(self, 400, {'error':'Invalid request'})
        except APIError as exc:
            reply(self, exc.status, {'error':exc.public_message})
        except Exception:
            reply(self, 503, {'error':'Checkout temporarily unavailable'})
