"""Server-side Hinton & Atlas paid-download primitives. No browser secrets."""
import base64
import hashlib
import secrets
import hmac
import json
import os
import re
import time
from datetime import datetime, timezone
from urllib.error import HTTPError, URLError
from urllib.parse import urlencode, quote
from urllib.request import Request, urlopen

SKU = re.compile(r'^HA-V\d{2}-(?:ADL|JNR)$')
LICENSE = re.compile(r'^HA-[A-F0-9]{24}$')
PATH = re.compile(r'^[a-zA-Z0-9_./-]+\.pdf$')

class APIError(Exception):
    def __init__(self, status, public_message):
        self.status = status
        self.public_message = public_message
        super().__init__(public_message)

def env(name):
    value = os.environ.get(name, '')
    if not value:
        raise APIError(503, 'This service is not configured')
    return value

def enabled(name):
    return os.environ.get(name) == '1'

def site_origin():
    v = env('HA_SITE_ORIGIN').rstrip('/')
    if not v.startswith('https://') or '?' in v or '#' in v:
        raise APIError(503, 'The store origin is not configured')
    return v

def request_json(url, *, method='GET', data=None, headers=None, max_bytes=3_000_000):
    request = Request(url, data=data, method=method, headers=headers or {})
    try:
        with urlopen(request, timeout=20) as response:
            raw = response.read(max_bytes + 1)
            if len(raw) > max_bytes:
                raise APIError(502, 'Backend response exceeded limit')
            if not raw:
                return None
            return json.loads(raw)
    except (HTTPError, URLError, ValueError) as exc:
        raise APIError(503, 'Temporary backend error') from exc

def supabase_root():
    root = env('HA_SUPABASE_URL').rstrip('/')
    if not root.startswith('https://'):
        raise APIError(503, 'The backend is not configured')
    return root

def service_headers():
    key = os.environ.get('HA_SUPABASE_SECRET_KEY') or os.environ.get('HA_SUPABASE_SERVICE_KEY')
    if not key: raise APIError(503, 'This service is not configured')
    headers = {'apikey':key, 'Accept':'application/json'}
    if not key.startswith('sb_secret_'): headers['Authorization'] = 'Bearer ' + key
    return headers

def verified_user(auth_header):
    match = re.fullmatch(r'Bearer ([a-zA-Z0-9_.-]{30,8192})', auth_header or '')
    if not match:
        raise APIError(401, 'Sign in required')
    headers = {'apikey':env('HA_SUPABASE_PUBLIC_KEY'), 'Authorization': 'Bearer ' + match.group(1)}
    req = Request(supabase_root() + '/auth/v1/user', headers=headers)
    try:
        with urlopen(req, timeout=15) as response:
            user = json.loads(response.read(100_000))
    except (HTTPError, URLError, ValueError) as exc:
        raise APIError(401, 'Invalid or expired sign-in') from exc
    if not isinstance(user, dict) or not re.fullmatch(r'[a-f0-9-]{36}', str(user.get('id',''))):
        raise APIError(401, 'Invalid or expired sign-in')
    return user

def db(table, *, method='GET', query=None, body=None, upsert=False):
    if table not in ('ha_store_products', 'ha_store_orders'):
        raise ValueError('Disallowed table')
    url = supabase_root() + '/rest/v1/' + table
    if query:
        url += '?' + urlencode(query, doseq=True)
    headers = service_headers()
    headers['Prefer'] = ('resolution=ignore-duplicates,return=representation' if upsert else 'return=representation')
    raw = None
    if body is not None:
        raw = json.dumps(body, separators=(',', ':')).encode('utf-8')
        headers['Content-Type'] = 'application/json'
    result = request_json(url, method=method, data=raw, headers=headers)
    if result is None:
        return []
    if not isinstance(result, list):
        raise APIError(503, 'Unexpected backend response')
    return result

def approved_product(sku):
    if not isinstance(sku, str) or not SKU.fullmatch(sku):
        raise APIError(400, 'Invalid book identifier')
    rows = db('ha_store_products', query={'sku':'eq.'+sku, 'sale_enabled':'eq.true', 'select':'*', 'limit':'1'})
    if not rows:
        raise APIError(409, 'This book is not on sale')
    row = rows[0]
    if not (row.get('approved_letter_path') and row.get('approved_a4_path') and row.get('approval_evidence_ref')):
        raise APIError(409, 'This book is not on sale')
    return row

def storage_master(path):
    if not isinstance(path, str) or not PATH.fullmatch(path) or '..' in path.split('/') or path.startswith('/'):
        raise APIError(503, 'Invalid master reference')
    url = supabase_root() + '/storage/v1/object/ha-approved-masters/' + quote(path, safe='/')
    req = Request(url, headers=service_headers())
    try:
        with urlopen(req, timeout=25) as response:
            raw = response.read(25_000_001)
            if len(raw) > 25_000_000:
                raise APIError(503, 'Master too large')
            return raw
    except (HTTPError, URLError) as exc:
        raise APIError(503, 'Approved master unavailable') from exc

def read_body(handler, max_bytes):
    try:
        length = int(handler.headers.get('Content-Length', '-1'))
    except ValueError:
        raise APIError(400, 'Invalid request size')
    if length < 1 or length > max_bytes:
        raise APIError(413, 'Request too large or empty')
    raw = handler.rfile.read(length)
    if len(raw) != length:
        raise APIError(400, 'Incomplete request')
    return raw

def reply(handler, status, payload):
    raw = json.dumps(payload, separators=(',', ':')).encode('utf-8')
    handler.send_response(status)
    handler.send_header('Content-Type', 'application/json; charset=utf-8')
    handler.send_header('Content-Length', str(len(raw)))
    handler.send_header('Cache-Control', 'no-store')
    handler.send_header('X-Content-Type-Options', 'nosniff')
    handler.end_headers()
    handler.wfile.write(raw)

def stripe_signature(raw, header, secret, *, now=None, tolerance=300):
    values = {}
    for part in (header or '').split(','):
        if '=' in part:
            k, v = part.split('=', 1)
            values.setdefault(k.strip(), []).append(v.strip())
    try:
        timestamp = int(values['t'][0])
    except (ValueError, IndexError, KeyError):
        return False
    now = int(time.time() if now is None else now)
    if abs(now-timestamp) > tolerance:
        return False
    expected = hmac.new(secret.encode(), str(timestamp).encode()+b'.'+raw, hashlib.sha256).hexdigest()
    return any(hmac.compare_digest(expected, v) for v in values.get('v1', []))

def timestamp_utc():
    return datetime.now(timezone.utc).isoformat()


# Buyer-specific, five-minute download links. They do not grant access by
# themselves: the download endpoint independently revalidates Supabase Auth.
TICKET_TTL_SECONDS = 300
RATE_WINDOW_SECONDS = 3600
MAX_DOWNLOADS_PER_HOUR = 30

def _ticket_signing_key():
    key = env('HA_DOWNLOAD_SIGNING_KEY').encode('utf-8')
    if len(key) < 32:
        raise APIError(503, 'The download service is not configured')
    return key

def _b64(raw):
    return base64.urlsafe_b64encode(raw).decode('ascii').rstrip('=')

def _unb64(value):
    if not re.fullmatch(r'[A-Za-z0-9_-]+', value):
        raise APIError(403, 'Invalid download link')
    try:
        return base64.urlsafe_b64decode(value + '=' * (-len(value) % 4))
    except (ValueError, base64.binascii.Error) as exc:
        raise APIError(403, 'Invalid download link') from exc

def mint_download_ticket(user_id, order_id, sku, fmt, *, now=None):
    if not (isinstance(user_id, str) and isinstance(order_id, str)
            and isinstance(sku, str) and SKU.fullmatch(sku)
            and fmt in ('digital_letter', 'digital_a4')):
        raise APIError(400, 'Invalid download request')
    now = int(time.time() if now is None else now)
    payload = {
        'v': 1, 'uid': user_id, 'oid': order_id, 'sku': sku, 'fmt': fmt,
        'iat': now, 'exp': now + TICKET_TTL_SECONDS,
        'nonce': secrets.token_hex(12)
    }
    body = _b64(json.dumps(payload, separators=(',', ':'), sort_keys=True).encode('utf-8'))
    signature = _b64(hmac.new(_ticket_signing_key(), body.encode('ascii'), hashlib.sha256).digest())
    return body + '.' + signature

def verify_download_ticket(ticket, user_id, *, now=None):
    if not isinstance(ticket, str) or len(ticket) > 2048 or ticket.count('.') != 1:
        raise APIError(403, 'Invalid download link')
    body, signature = ticket.split('.')
    expected = _b64(hmac.new(_ticket_signing_key(), body.encode('ascii'), hashlib.sha256).digest())
    if not hmac.compare_digest(expected, signature):
        raise APIError(403, 'Invalid download link')
    try:
        payload = json.loads(_unb64(body))
    except (json.JSONDecodeError, UnicodeDecodeError, ValueError) as exc:
        raise APIError(403, 'Invalid download link') from exc
    now = int(time.time() if now is None else now)
    if not (
        isinstance(payload, dict) and payload.get('v') == 1 and
        payload.get('uid') == user_id and
        isinstance(payload.get('oid'), str) and
        isinstance(payload.get('sku'), str) and SKU.fullmatch(payload['sku']) and
        payload.get('fmt') in ('digital_letter','digital_a4') and
        type(payload.get('iat')) is int and type(payload.get('exp')) is int and
        0 <= now - payload['iat'] <= TICKET_TTL_SECONDS and
        0 < payload['exp'] - now <= TICKET_TTL_SECONDS and
        payload['exp'] - payload['iat'] == TICKET_TTL_SECONDS
    ):
        raise APIError(403, 'Expired or invalid download link')
    return payload

def rate_window_update(order, *, now=None):
    """Return a conditional PostgREST update; no lifetime maximum.

    The returned query must include the previous counter values so a concurrent
    redemption cannot bypass the per-hour rate limit.
    """
    now = datetime.now(timezone.utc) if now is None else now
    start_raw = order.get('rate_window_started')
    old_window_count = order.get('rate_window_downloads')
    old_total = order.get('downloads')
    if type(old_total) is not int or old_total < 0 or type(old_window_count) is not int or old_window_count < 0:
        raise APIError(503, 'Download history unavailable')
    try:
        start = datetime.fromisoformat(start_raw.replace('Z', '+00:00'))
        if start.tzinfo is None:
            raise ValueError('Timestamp missing timezone')
    except (AttributeError, ValueError):
        raise APIError(503, 'Download history unavailable')
    delta = (now - start.astimezone(timezone.utc)).total_seconds()
    if delta < -60:
        raise APIError(503, 'Download clock mismatch')
    if delta >= RATE_WINDOW_SECONDS:
        next_window_start = now.isoformat()
        next_window_count = 1
    else:
        if old_window_count >= MAX_DOWNLOADS_PER_HOUR:
            raise APIError(429, 'Too many downloads; try again later')
        next_window_start = start_raw
        next_window_count = old_window_count + 1
    return (
        {
            'downloads': 'eq.' + str(old_total),
            'rate_window_downloads': 'eq.' + str(old_window_count),
            'rate_window_started': 'eq.' + start_raw,
        },
        {
            'downloads': old_total + 1,
            'rate_window_downloads': next_window_count,
            'rate_window_started': next_window_start,
        }
    )
