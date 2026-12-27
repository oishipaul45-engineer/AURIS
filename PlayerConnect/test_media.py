from test_auris import Fake,Status
from conversation import Conversation,Player
from media import scan
import unittest

def session(name,status=Status.PLAYING):
    p=Fake()
    p.source_app_user_model_id=name
    p.playback_status=status
    return p

class Checks(unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        self.spotify=session("SpotifyAB.SpotifyMusic_123!Spotify")
        self.yt=session("Chrome")
        self.sessions=[self.spotify,self.yt]
        self.current=self.yt
        self.controller=Player(self,Status,Conversation(2),lambda *a,**kw:None)
    def get_current_session(self):return self.current
    def get_sessions(self):return self.sessions
    def test_current(self):
        self.assertIs(self.controller.selected(),self.yt)
    def test_browser(self):
        self.controller.target='Browser'
        self.current=self.spotify
        self.assertIs(self.controller.selected(),self.yt)
    def test_spotify(self):
        self.controller.target='Spotify'
        self.assertIs(self.controller.selected(),self.spotify)
    def test_only_current(self):
        self.sessions=[]
        self.assertIs(self.controller.selected(),self.yt)
    def test_stale(self):
        self.yt.playback_status=Status.PAUSED
        self.assertIs(self.controller.selected(),self.spotify)
    def test_no_session(self):
        self.sessions=[]
        self.current=None
        self.assertIn('No Windows',scan(self,Status)[2])
    def test_closed(self):
        self.yt.get_playback_info=lambda:1/0
        self.assertIs(self.controller.selected(),self.spotify)
    async def test_no_wrong_pause(self):
        self.controller.target='Browser'
        self.sessions=[self.spotify]
        self.current=self.spotify
        await self.controller.hit()
        self.assertEqual(self.spotify.playback_status,Status.PLAYING)
    async def test_player_changed(self):
        await self.controller.hit()
        self.assertEqual(self.yt.playback_status,Status.PAUSED)
        self.assertEqual(self.spotify.playback_status,Status.PLAYING)
        await self.controller.step(False)
        self.assertIsNone(self.controller.owner)
