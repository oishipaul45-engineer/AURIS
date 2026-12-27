import unittest
import listener as l

class Nicknames(unittest.TestCase):
    def test_load(self):
        profiles=l.nickname_profiles(["Gun Gun","Gungun","CHINI","Other"])
        self.assertEqual(set(profiles),{"gungun","chini"})
        for threshold,(w,a,b,c) in profiles.values():
            self.assertEqual(w.shape,(228,32))
            self.assertEqual(b.shape,(32,1))
    def test_opt_in(self):
        self.assertEqual(l.nickname_profiles(["Oishi"]),{})
    def test_quiet(self):
        det=l.Calls(None,True,l.local_profile("Oishi","",True),70,l.nickname_profiles(["Gungun","Chini"]))
        for i in range(20):
            self.assertFalse(det.feed(l.np.zeros(1600,dtype="int16")))
