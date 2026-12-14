import tempfile
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor
from mock_fulfillment import MockLedger
from test_render_proof import reject

with tempfile.TemporaryDirectory(prefix='ha-test-') as d:
    db=MockLedger(Path(d)/'ledger.sqlite')
    lid,t=db.issue_test_order('test_order1','test_buyer','HA-TEST',now=100)
    reject(lambda:db.issue_test_order('test_order1','test_buyer','HA-TEST',now=100))
    reject(lambda:db.issue_test_order('real_order','test_buyer','HA-TEST'))
    reject(lambda:db.redeem(t,'test_other','HA-TEST',now=101))
    reject(lambda:db.redeem(t,'test_buyer','OTHER',now=101))
    def download(_):
        try: return db.redeem(t,'test_buyer','HA-TEST',now=101)==lid
        except ValueError: return False
    with ThreadPoolExecutor(max_workers=12) as e:
        assert sum(e.map(download,range(36)))==30
    reject(lambda:db.redeem(t,'test_buyer','HA-TEST',now=101))
    assert db.redeem(t,'test_buyer','HA-TEST',now=100+72*3600)==lid
    assert db.connect().execute('SELECT downloads FROM mock_orders WHERE id=?',('test_order1',)).fetchone()[0]==31
    print('PASS: mock identities, permanent ownership, hourly throttle, concurrent redemption and unlimited lifetime use')
