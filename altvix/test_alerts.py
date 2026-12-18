import unittest
from alerts import levels,chart
class Levels(unittest.TestCase):
    def test_levels(self):
        for side in [-1,1]:
            for method,risk in [('atr',3),('swing',1.5)]:
                v=levels([[101,99,100]]*80,100,side,'.01',method)
                self.assertEqual(float(v['tp']),100+side*2*risk)
                self.assertEqual(float(v['sl']),100-side*risk)
    def test_invalid(self):
        for rows in [[],[[100,100,100]]*80,[[101,102,103]]*80]:
            with self.assertRaises(ValueError):levels(rows,100,1,'.01','swing')
        with self.assertRaises(ValueError):chart('ETH&x')
    def test_precision(self):
        for side in [1,-1]:
            v=levels([[.00001001,.00000999,.00001000]]*80,'.00001000',side,'.00000001','swing')
            self.assertNotIn('e-',v['tp'])
            self.assertAlmostEqual(float(v['tp']),.00001+side*4e-8)
if __name__=='__main__':unittest.main()
