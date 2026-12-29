import unittest, asyncio
from conversation import Conversation, Player, names


class Status:
    PLAYING = 1
    PAUSED = 2


class Fake:
    def __init__(self):
        self.playback_status = 1
        self.starts = 0

    def get_playback_info(self):
        return self

    async def try_pause_async(self):
        self.playback_status = 2
        return True

    async def try_play_async(self):
        self.starts += 1
        self.playback_status = 1
        return True


class Tests(unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        self.p = Fake()
        self.sessions = [self.p]
        self.c = Conversation(2)
        self.player = Player(self, Status, self.c, lambda *a, **k: None)

    def get_sessions(self):
        return self.sessions

    def test_names(self):
        self.assertEqual(names("Oishu, oishu; Oy She, Ash"), ["Oishu", "Oy She", "Ash"])

    def test_invalid(self):
        for raw in ["a", "A12", ",".join("Name" + x for x in "abcdefghi")]:
            with self.assertRaises(ValueError):
                names(raw)

    def test_adaptive(self):
        for _ in range(12):
            self.c.feed(True)
        self.assertEqual(self.c.left, 3)
        for _ in range(150):
            self.c.feed(True)
        self.assertEqual(self.c.left, 5)

    def test_custom(self):
        c = Conversation(3.5, False)
        for _ in range(90):
            c.feed(True)
        self.assertEqual(c.left, 3.5)

    async def test_pause_resume_once(self):
        await self.player.hit()
        for _ in range(19):
            await self.player.step(False)
        self.assertEqual(self.p.starts, 0)
        await self.player.step(False)
        self.assertEqual(self.p.starts, 1)
        for _ in range(30):
            await self.player.step(False)
        self.assertEqual(self.p.starts, 1)

    async def test_reset(self):
        await self.player.hit()
        for event in [
            dict(voice=True),
            dict(voice=False, called=True),
            dict(voice=False, gap=True),
        ]:
            for _ in range(19):
                await self.player.step(False)
            await self.player.step(**event)
            self.assertEqual(self.c.left, 2)
        self.assertEqual(self.p.starts, 0)

    async def test_manual_pause(self):
        self.p.playback_status = 2
        await self.player.hit()
        for _ in range(30):
            await self.player.step(False)
        self.assertEqual(self.p.starts, 0)

    async def test_hold(self):
        await self.player.hit()
        await self.player.step(False, hold=True)
        self.assertIsNone(self.player.owner)
        self.assertEqual(self.p.playback_status, 2)

    async def test_second_player(self):
        await self.player.hit()
        self.sessions.append(Fake())
        await self.player.step(False)
        self.assertIsNone(self.player.owner)
        self.assertEqual(self.p.playback_status, 2)

    async def test_multiple(self):
        self.sessions.append(Fake())
        await self.player.hit()
        self.assertEqual(self.p.playback_status, 1)

    async def test_manual_restart(self):
        await self.player.hit()
        await self.player.step(True)
        self.p.playback_status = 1
        await self.player.step(False)
        self.assertIsNone(self.player.owner)

    def test_words(self):
        from unittest.mock import patch
        from pathlib import Path
        import listener

        with patch("listener.check_model"), patch(
            "sentencepiece.SentencePieceProcessor"
        ) as sp, patch(
            "sherpa_onnx.OnlineRecognizer.from_transducer"
        ) as engine:
            sp.return_value.get_piece_size.return_value = 2
            sp.return_value.id_to_piece.side_effect = ["<unk>", "A"]
            sp.return_value.get_score.return_value = -1.0
            engine.side_effect = lambda **k: (
                Path(k["hotwords_file"]).read_text(encoding="utf-8")
            )

            txt, _ = listener.make_model(
                "Oishi", "Oy she", ["Oishu", "Ash"], 70
            )
            self.assertIn("OISHU", txt)
            self.assertIn("ASH", txt)
            self.assertIn("OY SHE", txt)

    def test_audio_frame(self):
        import listener as l
        import numpy as np

        det = l.Calls(None, True, l.local_profile("Oishi", "", True), 70)
        self.assertFalse(det.feed(np.zeros((1600, 1), dtype="int16")))
        self.assertTrue(det.quiet)


if __name__ == "__main__":
    unittest.main()
