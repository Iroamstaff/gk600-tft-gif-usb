# SPDX-License-Identifier: MIT
"""copies.py - the blocks of the keyboard on the cable, as last read from it or written to it.

They only mean something for that very keyboard: as soon as another number is on the cable (hw.Link), they are
forgotten. A block is never written before what the keyboard held there has been read once, so that it can be
kept: first_read(block, data) is called for that, sent(block, data) after each write the keyboard confirmed. After a
write that it did not confirm, nobody knows what it holds there any more, until that block is read again."""

from .. import hw


class Copies:
    def __init__(self, link, log=lambda m: None):
        self.link, self.log = link, log
        self.plug, self._data, self.unsupported, self._doubt = 0, {}, set(), set()
        self.count = 0                               # goes up whenever one of them changes
        self.new_keyboard = lambda: None             # what the panel keeps from them: its automatic backup
        self.first_read = self.sent = lambda block, data: None

    def belong_to(self, plug):
        """The session tells which keyboard is open."""
        if plug != self.plug:
            self.plug, self._data, self.unsupported, self._doubt = plug, {}, set(), set()
            self.count += 1
            self.new_keyboard()

    @property
    def current(self):
        return self.link.holds(self.plug)

    def get(self, block):
        """The bytes of a block, or None when this keyboard's are not known."""
        return self._data.get(block) if self.current and block not in self._doubt else None

    def cannot(self, block):
        """True when this keyboard's firmware does not know how to give that block."""
        return self.current and block in self.unsupported

    def _keep(self, block, data):
        if self._data.get(block) != data or block in self._doubt:
            self._data[block] = data
            self._doubt.discard(block)
            self.count += 1

    # ------------------------------------------------------------ with the keyboard open (Session.run)
    def read(self, t, block):
        """None when the firmware cannot give it."""
        if block in self.unsupported:
            return None
        try:
            data = hw.blocks.read_block(t, block, log=self.log)
        except hw.NotSupported as e:
            self.unsupported.add(block)
            self.count += 1
            self.log(str(e))
            return None
        new = block not in self._data
        self._keep(block, data)
        if new:
            self.first_read(block, data)
        return data

    def write(self, t, block, data):
        if block not in self._data:
            self.read(t, block)
        try:
            hw.blocks.write_block(t, block, data, log=self.log)
        except Exception:
            self._doubt.add(block)
            self.count += 1
            raise
        self._keep(block, data)
        self.sent(block, data)
