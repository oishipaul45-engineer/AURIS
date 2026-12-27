"""Playback policy. Each valid input frame represents 100 milliseconds."""

import re
from media import scan,title


def names(raw):
    items = []
    for word in raw.replace(";", ",").split(","):
        word = " ".join(word.split())
        if not word:
            continue
        if not re.fullmatch("[A-Za-z][A-Za-z '-]{0,34}[A-Za-z]", word):
            raise ValueError(
                "Use English letters for nicknames, at least two letters per name."
            )
        if word.casefold() not in [v.casefold() for v in items]:
            items.append(word)
    if len(items) > 8:
        raise ValueError("Use up to eight nicknames.")
    return items


class Conversation:
    def __init__(self, delay, adaptive=True):
        self.base = int(round(delay * 10))
        self.adaptive = adaptive
        self.reset()

    def reset(self):
        self.quiet = self.voiced = 0
        self.target = self.base

    def feed(self, speech, called=False, gap=False):
        if gap or speech or called:
            self.quiet = 0
            if speech and not gap:
                self.voiced += 1
            if self.adaptive and self.voiced >= 12:
                self.target = self.base + min(30, 10 * (1 + self.voiced // 40))
        else:
            self.quiet += 1
        return self.quiet >= self.target

    @property
    def left(self):
        return max(0, self.target - self.quiet) / 10


class Player:
    def __init__(self, manager, status, policy, notify):
        self.manager, self.status, self.policy, self.notify = (
            manager,
            status,
            policy,
            notify,
        )
        self.owner = None
        self.target="Auto"
        self.last_report=""

    def inspect(self):
        playing,selected,msg=scan(self.manager,self.status,self.target)
        if msg!=self.last_report:
            self.last_report=msg
            self.notify("media",msg)
        return playing,selected

    def players(self):
        return self.inspect()[0]

    def selected(self):
        return self.inspect()[1]

    def release(self, reason):
        self.owner = None
        self.notify("waiting", reason)

    async def hit(self):
        if self.owner is not None:
            return
        p = self.selected()
        if p is None:
            self.notify("waiting","Name heard · no selected player")
            return
        try:
            ok = await p.try_pause_async()
        except Exception:
            self.notify("listening","Name heard · "+title(p)+" could not pause")
            return
        if ok:
            self.owner = p
            self.policy.reset()
            self.pending = 7
            self.notify("paused", "Name heard · "+title(p)+" paused", heard=True)
        else:
            self.notify("listening", "Name heard · "+title(p)+" declined pause")

    async def step(self, voice, called=False, gap=False, hold=False):
        p = self.owner
        if p is None:
            return
        if hold:
            return self.release("Left paused · resume in your player")
        try:
            state = p.get_playback_info().playback_status
        except Exception:
            return self.release("Player closed · resume cancelled")
        if state != self.status.PAUSED:
            if state == self.status.PLAYING and self.pending:
                self.pending -= 1
                self.policy.feed(False, gap=True)
                return
            return self.release("Playback changed · automatic resume cancelled")
        self.pending = 0
        if self.players():
            return self.release("Other playback active · original left paused")
        if self.policy.feed(voice, called, gap):
            self.owner = None
            try:
                if p.get_playback_info().playback_status != self.status.PAUSED or self.players():
                    return
                ok = await p.try_play_async()
            except Exception:
                return self.release("Player unavailable · resume manually")
            self.notify(
                "listening" if ok else "waiting",
                "Music resumed" if ok else "Resume in your player",
                resumed=bool(ok),
            )
