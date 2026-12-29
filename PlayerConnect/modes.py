"""AURIS 2.1 mode policy. Does not change Windows master volume."""
from conversation import names
MODES = {
    "Music": "Pause the selected player and resume after quiet.",
    "Study": "Only the words below can pause playback. Your usual name list is saved.",
    "Gaming": "Lower the selected app to 25% of its previous volume, then fade back.",
    "Cinema": "Pause supported video players. Allow two extra quiet seconds before resuming.",
    "Meeting": "Block the microphone for 30 minutes. Listening stays off when the timer ends.",
    "Do Not Disturb": "Block microphone access until you choose another mode."
}
BLOCKED = ("Meeting","Do Not Disturb")

def effective(cfg):
    mode=cfg.get("preset","Music")
    if mode not in MODES or mode in BLOCKED:
        raise ValueError("Microphone blocked by selected mode.")
    out=cfg.copy()
    if mode=="Study":
        words=names(cfg.get("focus",""))
        if not words:
            raise ValueError("Enter at least one study keyword.")
        out.update(name=words[0],aliases=words[1:],sound="")
    if mode=="Cinema":
        out["delay"]+=2
    return out

def sessions():
    from pycaw.utils import AudioUtilities
    result={}
    for s in AudioUtilities.GetAllSessions():
        try:
            if s.Process and s.ProcessId:
                result[s.InstanceIdentifier]=(s.Process.name(),s)
        except Exception:
            continue
    return result

class Duck:
    def __init__(self):
        self.volume=None
        self.step=0
    def lower(self,volume):
        if self.volume is not None:
            self.step=0
            return
        start=float(volume.GetMasterVolume())
        if start<.001 or volume.GetMute():
            raise ValueError("The selected app is silent.")
        self.start=start
        self.last=start*.25
        volume.SetMasterVolume(self.last,None)
        self.volume=volume
        self.step=0
    def restore(self,immediate=False):
        if self.volume is None:return False
        try:
            if abs(self.volume.GetMasterVolume()-self.last)>.001:
                self.volume=None
                return False
            self.step=12 if immediate else self.step+1
            self.last=self.start*(.25+.75*self.step/12)
            self.volume.SetMasterVolume(self.last,None)
            if self.step>=12:self.volume=None
            return self.volume is not None
        except Exception:
            self.volume=None
            raise
