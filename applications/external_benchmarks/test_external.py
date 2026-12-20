import unittest
import numpy as np
from grid_load import candidate, stats, LAG
from ai_ragtruth import confusion

class Controls(unittest.TestCase):
    def test_no_future_label(self):
        y=np.ones(120)*10
        p=np.ones(120)*8
        a=candidate(y,p,0.2)
        y[60]=1000
        b=candidate(y,p,0.2)
        np.testing.assert_array_equal(a[:60+LAG],b[:60+LAG])
        self.assertNotEqual(a[60+LAG],b[60+LAG])
    def test_missing_not_zero(self):
        y=np.ones(100)*10
        p=np.ones(100)*8
        y[0]=np.nan
        self.assertEqual(candidate(y,p,0.2)[LAG],8)
    def test_exact_rounded_losses(self):
        y=np.array([1.,2.,4.])
        p=np.array([2.,4.,99.])
        s=stats(y,p,np.array([True,True,False]))
        self.assertEqual(s["absolute_error_milli_mw"],3000)
        self.assertEqual(s["squared_error_milli_mw2"],5000000)
        self.assertEqual(s["mae_mw"],1.5)
    def test_confusion(self):
        c=confusion([(True,True),(False,True),(True,False),(False,False)])
        self.assertEqual((c["tp"],c["tn"],c["fp"],c["fn"]),(1,1,1,1))
        self.assertEqual(c["balanced_accuracy"],0.5)
if __name__=="__main__":unittest.main()
