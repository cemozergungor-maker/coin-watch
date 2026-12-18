import unittest
from run import eligible,add_levels,H
from engine import bars
class Guard(unittest.TestCase):
    def test_late_and_duplicate(self):
        t=500*H
        e={'symbol':'SOL','direction':'SHORT','t':t}
        self.assertTrue(eligible(e,t,t+5000,{}))
        for seen in [t,t-H,t-12*H]:self.assertFalse(eligible(e,t,t+5000,{'SOL':seen}))
        self.assertFalse(eligible(e,t,t+H,{}))
        self.assertFalse(eligible(e,t,t-1,{}))
        self.assertTrue(eligible(e,t,t+2000,{'SOL':t-13*H}))
    def test_missing(self):
        with self.assertRaises(KeyError):bars([],123*H,H,1)
    def test_pine(self):
        from alerts import text_for
        e=add_levels({'symbol':'SOL','candles':[[101,99,100]]*80,'ref':100,'side':-1},1797606000000,'.01')
        self.assertIn('SOLUSDT.P|1797606000000|SHORT|100|97.00|101.50',text_for(e))
