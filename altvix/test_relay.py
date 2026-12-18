import unittest
from relay import validate,H
class Relay(unittest.TestCase):
    def test_validate(self):
        t=1797606000000
        for s in ['SOLUSDT.P|1797606000000|LONG|100|104|98','ETHUSDT.P|1797606000000|SHORT|100|96|102']:
            self.assertEqual(validate(s,t+50)['t'],t)
            for bad,stamp in [(s,t-1),(s,t+H),(s+'|extra',t),(s.replace('100','101'),t),(s.replace('USDT','BTC'),t),('',t)]:
                with self.assertRaises(ValueError):validate(bad,stamp)
