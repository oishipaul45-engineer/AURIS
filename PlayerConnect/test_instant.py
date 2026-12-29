import io
import unittest
from unittest.mock import patch,MagicMock
import listener as l

class Instant(unittest.TestCase):
    def test_repeated(self):
        self.assertIn("GUN GUN",l.spellings("Gungun","")[0])
        self.assertIn("CHEE NEE",l.spellings("Chini","")[0])
        self.assertIn("MIMI",l.spellings("Mimi","")[0])
        self.assertIn("MI MI",l.spellings("Mimi","")[0])

    def test_new_name(self):
        self.assertIsNone(l.local_profile("Priya","",False))
        with patch.object(l,'make_whisper_model',return_value=(None,False)):
            labels,make=l.prepare(dict(name="Priya",sound="",aliases=["Gungun","Chini"],level=70))
            first=make()
            self.assertEqual(first.labels['NAME2'],'Chini')
            self.assertEqual(len(first.profiles),2)
            labels,make=l.prepare(dict(name="Mira",sound="",aliases=[],level=70))
            second=make()
            self.assertFalse(second.profiles)
            self.assertEqual(second.labels,{'NAME0':'Mira'})
            self.assertFalse(second.feed(l.np.zeros(1600,dtype='int16')))

    def test_detect_new(self):
        engine=MagicMock()
        engine.is_ready.side_effect=[True,False]
        engine.get_result.return_value='NAME1'
        with patch.object(l,'make_whisper_model',return_value=(engine,False)):
            _,make=l.prepare(dict(name="Priya",sound="",aliases=["Mira"],level=70))
            det=make()
            self.assertTrue(det._match_transcript("NAME1"))
            self.assertEqual(det.label,"Mira")

    def test_control(self):
        try:
            l.control(io.BytesIO(b'{"name":"Maya"}\nH\nX\n'))
            self.assertEqual(l.updates.get_nowait()["name"],"Maya")
            self.assertTrue(l.hold.is_set())
            self.assertTrue(l.stop.is_set())
        finally:
            l.hold.clear()
            l.stop.clear()
