import unittest
from modes import Duck,effective
class Volume:
    def __init__(self):
        self.value=.8
    def GetMasterVolume(self):return self.value
    def SetMasterVolume(self,v,context):self.value=v
    def GetMute(self):return False

class Modes(unittest.TestCase):
    def setUp(self):
        self.cfg=dict(name="Mira",aliases=["Mini"],delay=2,sound="Meera",focus="Anu, hello")
        self.v=Volume()
        self.d=Duck()
    def test_music(self):
        self.assertEqual(effective(self.cfg),self.cfg)
    def test_study(self):
        out=effective(dict(self.cfg,preset="Study"))
        self.assertEqual((out["name"],out["aliases"],out["sound"]),("Anu",["hello"],""))
        self.assertEqual(self.cfg['name'],'Mira')
    def test_empty(self):
        with self.assertRaises(ValueError):effective(dict(self.cfg,preset="Study",focus=""))
    def test_cinema(self):
        self.assertEqual(effective(dict(self.cfg,preset="Cinema"))["delay"],4)
    def test_block(self):
        for mode in ["Meeting","Do Not Disturb","bad"]:
            with self.assertRaises(ValueError):effective(dict(self.cfg,preset=mode))
    def test_duck(self):
        self.d.lower(self.v)
        self.assertAlmostEqual(self.v.value,.2)
        for _ in range(12):
            last=self.v.value
            self.d.restore()
            self.assertGreater(self.v.value,last)
        self.assertAlmostEqual(self.v.value,.8)
    def test_manual(self):
        self.d.lower(self.v)
        self.v.value=.3
        self.assertFalse(self.d.restore(True))
        self.assertEqual(self.v.value,.3)
    def test_stop(self):
        self.d.lower(self.v)
        self.d.restore(True)
        self.assertEqual(self.v.value,.8)
    def test_repeat(self):
        self.d.lower(self.v)
        self.d.restore()
        self.d.lower(self.v)
        self.d.restore(True)
        self.assertEqual(self.v.value,.8)
    def test_mute(self):
        self.v.value=0
        with self.assertRaises(ValueError):self.d.lower(self.v)
