# SPDX-License-Identifier: MIT
"""The microphone and the volume of the PC, in a band over the screen of the keyboard: its home screen or its standby clock.

The band is drawn by the modified firmware (04 CE), in RAM. Two rules:

  - a microphone is never shown for good. "ON AIR" would stay on the screen of a keyboard that was unplugged or whose panel was
    killed: it is shown for 15 s, and told again every 7 s. The keyboard draws nothing again when nothing changed;
  - the volume shows when it changes, then goes. A microphone beside it stays when it goes (pin), without an end this time:
    it is told again at once, with its 15 s.

What is read on the PC is in sensor.py. When it is sent, and what a refusal means: gk600/core/live.py."""

from ...hw.ff13 import MIC_MUTED, MIC_OFF, MIC_ON, TICKS_S, TTL_MS
from .sensor import Sensor

MIC_MS, RENEW_S = 15000, 7.0
NEWS_S = 2.0                    # a volume that could not be shown within that time is no news any more
NIGHT = 1                       # how much darker at night: each colour halved, 128 at most, like the clocks of the themes
AUTO = "auto"
NEVER = float("inf")


def follow():
    """What is followed on this PC."""
    return Sensor()


class Show:
    """What the PC says, what is on the screen, and what is due. left: something is on the screen that this panel did not put there."""

    def __init__(self, left):
        self.pc = None                               # the last sensor.Reading
        self.volume = None                           # (output, level, muted), None without an output
        self.moved_at = None                         # when the volume changed, as long as that was not shown
        self.lost()
        self.gone_at = NEVER if left else 0.0

    def lost(self):
        """The keyboard took the band away by itself: it sleeps, or shows a menu or a GIF."""
        self.mic = None                              # (microphone, dim) on the screen
        self.told_at = -NEVER                        # when it was shown alone. A bar counts for nothing: after it, it is told again
        self.bar_until = 0.0                         # the end of the bar on the screen
        self.gone_at = 0.0                           # when nothing will be left of the band, even if nobody does anything

    def look(self, reading, now):
        """A volume that is another one because the output is another one did not change."""
        self.pc, before = reading, self.volume
        self.volume = None if reading.level is None else (reading.output, reading.level, reading.muted)
        if not self.volume or not before or self.volume[0] != before[0]:
            self.moved_at = None
        elif self.volume != before:
            self.moved_at = now

    def frame(self, data, now, night):
        """What to send: the arguments of hw.ff13.Audio.update, {} to take the band away, or None when there is nothing to do."""
        dim = data["night_dim"] if data["night_dim"] != AUTO else NIGHT if night else 0
        mic, heard = self.pc.mic if data["show_mic"] else MIC_OFF, data["show_volume"] and self.volume is not None
        if self.moved_at is not None and not (heard and now - self.moved_at < NEWS_S):
            self.moved_at = None
        if self.moved_at is not None:
            return self._bar(mic, dim, data["volume_ttl_ms"])
        if heard and now < self.bar_until:           # the microphone changed meanwhile: the same bar, for the time it has left
            return self._bar(mic, dim, max(TTL_MS[0], round(1000 * (self.bar_until - now)))) if (mic, dim) != self.mic else None
        if mic:
            return {"mic": mic, "ttl_ms": MIC_MS, "dim": dim} if (mic, dim) != self.mic or now - self.told_at >= RENEW_S else None
        return {} if now < self.gone_at else None

    def _bar(self, mic, dim, ttl_ms):
        _, level, muted = self.volume
        return dict({"mic": mic, "pin": True} if mic else {}, level=level, muted=muted, ttl_ms=ttl_ms, dim=dim)

    def sent(self, frame, now, answer):
        """It went through. answer: hw.ff13.AudioState."""
        until, bar = now + answer.rem_ticks / TICKS_S, "level" in frame
        self.mic = frame.get("mic", MIC_OFF), frame.get("dim", 0)
        self.told_at = now if frame and not bar else -NEVER
        self.bar_until = until if bar else 0.0
        self.gone_at = NEVER if frame.get("pin") else until
        if bar:
            self.moved_at = None

    def says(self):
        """What the PC says, for the page. mic: null, there is none; "on" or "muted". level: null without an output."""
        pc = self.pc
        return {"mic": {MIC_ON: "on", MIC_MUTED: "muted"}.get(pc.mic), "level": pc.level, "muted": pc.muted} if pc else None
