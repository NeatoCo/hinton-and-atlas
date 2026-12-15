"""Local TEST-ONLY fulfillment ledger; never used for real payments."""
import hashlib, os, secrets, sqlite3, time
from contextlib import closing
from render_proof import private, require

RATE_WINDOW_SECONDS = 3600
MAX_PER_HOUR = 30

class MockLedger:
    def __init__(self, db):
        self.db = private(db)
        self.db.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
        if not self.db.exists():
            fd=os.open(self.db, os.O_CREAT|os.O_EXCL|os.O_WRONLY, 0o600)
            os.close(fd)
        with closing(self.connect()) as c, c:
            c.execute("""CREATE TABLE IF NOT EXISTS mock_orders (
                id TEXT PRIMARY KEY,
                principal TEXT NOT NULL,
                sku TEXT NOT NULL,
                license TEXT UNIQUE NOT NULL,
                token_hash TEXT UNIQUE NOT NULL,
                status TEXT NOT NULL DEFAULT 'paid',
                downloads INTEGER NOT NULL DEFAULT 0,
                rate_window_start INTEGER NOT NULL,
                rate_window_count INTEGER NOT NULL DEFAULT 0
            )""")
    def connect(self):
        return sqlite3.connect(self.db, timeout=10, isolation_level=None)
    def issue_test_order(self, order_id, principal, sku, *, now=None):
        require(order_id.startswith('test_') and principal.startswith('test_') and bool(sku), 'Mock identities only')
        token=secrets.token_urlsafe(32)
        license_id='HA-'+secrets.token_hex(12).upper()
        now=int(time.time() if now is None else now)
        with closing(self.connect()) as c:
            c.execute('BEGIN IMMEDIATE')
            require(c.execute('SELECT 1 FROM mock_orders WHERE id=?',(order_id,)).fetchone() is None, 'Duplicate mock order')
            c.execute('INSERT INTO mock_orders(id,principal,sku,license,token_hash,rate_window_start) VALUES(?,?,?,?,?,?)',
                (order_id,principal,sku,license_id,hashlib.sha256(token.encode()).hexdigest(),now))
            c.commit()
        return license_id,token
    def redeem(self, token, principal, sku, *, now=None):
        require(isinstance(token,str) and bool(token) and isinstance(principal,str) and principal.startswith('test_'), 'Unauthorized')
        now=int(time.time() if now is None else now)
        with closing(self.connect()) as c:
            c.execute('BEGIN IMMEDIATE')
            row=c.execute("""SELECT id,license,rate_window_start,rate_window_count
                             FROM mock_orders WHERE token_hash=? AND principal=? AND sku=? AND status='paid'""",
                (hashlib.sha256(token.encode()).hexdigest(),principal,sku)).fetchone()
            require(row is not None, 'Unauthorized or revoked')
            order_id, license_id, start, count = row
            if now >= start + RATE_WINDOW_SECONDS:
                start, count = now, 0
            require(count < MAX_PER_HOUR, 'Temporary hourly download throttle')
            c.execute('UPDATE mock_orders SET downloads=downloads+1, rate_window_start=?, rate_window_count=? WHERE id=?',
                (start, count+1, order_id))
            c.commit()
        return license_id
