# gk600/hw: the keyboard, and nothing else

The lowest layer of the panel. It is the only code that imports `hidapi`, builds `04 xx` frames or
knows an address of the screen's memory. It knows nothing of GIFs, themes, profiles or web pages: raw
bytes go in and out. Everything above it ([gk600/core](../core/README.md), `panneau/`, `restauration/`) goes through it.

| File | What it holds |
|---|---|
| `devices.json`, `devices.py` | the keyboards: USB ids, names, validated firmwares, screens with artwork of their own, refused look-alikes, programs to close first |
| `memmap.json`, `memmap.py` | the screen's 16 MiB: which area starts and ends where, and the icons the firmware draws over the home screen. An area over another one, or an icon out of its place, is refused when the file is loaded |
| `protocol.py` | commands, handshake, pages of the screen (`04 38`, `04 72`), time (`04 28`), standby clock (`04 CB`) |
| `blocks.py` | keys, Fn layer, colours, lighting, macros, settings: checked writes, double reads |
| `keys.py` | the numbers of the keys, which are those of their lights: two of them have two. `FN` is the one that nobody can change |
| `actions.json`, `actions.py` | what a key does, in one layer: its 4 bytes, both ways, and the lists of everything that can be given to it, with their names |
| `lights.py` | the 64 bytes that say how the keyboard is lit: an effect, or a colour for each key |
| `usb.py` | hidapi: what is plugged in, `select_keyboard`, `HidTransport`, `Watch`, and `UsbBackend`, which puts them together |
| `link.py` | which keyboard is on the cable, and since when |
| `errors.py` | `HwError` and its codes. A decision is taken from the code, never from the words |

## Which keyboard is it?

A GK600 has no serial number. Two of them with the same firmware look the same over USB, and in the same
port they even get the same HID path. So nothing is ever remembered "for this model": it is remembered for
a number, `link.plug`, which goes up each time a keyboard arrives.

```python
from gk600 import hw

usb = hw.UsbBackend()
link = hw.Link(usb)
link.on_change(lambda e: print(e.kind, e.plug, e.reason))     # "unplugged" 3 "ended", then "plugged" 4 None

link.look()                       # to call every few seconds
info = usb.select(print)          # the one keyboard on the cable, or HwError
t = usb.open(info)
try:
    n = link.hold(info)           # its number; from now on a watch tells when it leaves
    cache = n, hw.blocks.read_block(t, "keys")
finally:
    t.close()

if link.holds(cache[0]):          # False as soon as it left, even if an identical one took its place
    print(cache[1][:16].hex())
```

The number goes up when USB no longer lists the keyboard, when its HID path, model or firmware changes, when
another program was driving it, when there were several, when nobody looked for 15 seconds, when a screen write
stopped in the middle, and when the watch ended.

The **watch** is a second handle on the keyboard, kept open between operations and read by a thread of its own.
Nothing is sent through it. Windows ends it for good when the keyboard leaves, so a swap is seen even if it
happens between two looks, in the same port, with an identical keyboard. It is closed while pages are being
written (`link.alone`): nothing else is open on the keyboard then, as in every version so far. When it ends, the
number goes up at once. If the keyboard then never stopped being there for 1.5 seconds, the watch had ended for
nothing: none is opened for 30 seconds, so that the page does not read everything again and again. (Windows may show
for a moment a keyboard that has just left: that is not a false alarm.) On Linux and macOS, or on a PC where watches
do not work, the other rules remain.

## Adding something

(To the panel: see [gk600/features](../features/README.md). Here, only what is about the keyboard itself.)

- **A validated firmware**: one line in `devices.json`, and the same in `restauration/gk600_easy.ps1` (a test
  compares them). Only after a real screen write on a real keyboard.
- **A keyboard of the same platform**: one entry in `keyboards`. `own_art` when its screen holds pictures that
  no public backup can bring back; `check_collections` when its USB ids are shared with other devices.
- **An area of the screen's memory, or an icon of the home screen**: one entry in `memmap.json`. Everything that writes or
  draws there takes the address from `hw.memmap`.
- **A command**: a function in `protocol.py` that takes the transport `t`. Frames read in a firmware or in MSI's
  software get tried on the emulated firmware first (`restauration/tests`), then on a keyboard.
- **Something a keyboard may or may not be able to do**: a word in `devices.abilities()`, for the `needs` of the features.
- **An error**: a code in `errors.py`, and its sentence (`e_` + code) in both languages, for each interface: in
  `panneau/web/index.html`, and in `gk600/app/fr.json` and `en.json`.

Checked by [`panneau/tests/test_hw.py`](../../panneau/tests/test_hw.py) (rules, data, errors, which keyboard) and
[`test_reference.py`](../../panneau/tests/test_reference.py) (same bytes as before).
