# gk600/hw: the keyboard, and nothing else

The lowest layer of the panel. It is the only code that imports `hidapi`, builds `04 xx` frames or
knows an address of the screen's memory. It knows nothing of GIFs, themes, profiles or web pages: raw
bytes go in and out. Everything above it ([gk600/core](../core/README.md), `panneau/`, `restauration/`) goes through it.

| File | What it holds |
|---|---|
| `devices.json`, `devices.py` | the keyboards: USB ids, names, validated firmwares, screens with artwork of their own, refused look-alikes, programs to close first |
| `memmap.json`, `memmap.py` | the screen's 16 MiB: which area starts and ends where, and the icons the firmware draws over the home screen. An area over another one, or an icon out of its place, is refused when the file is loaded |
| `protocol.py` | commands, handshake, pages of the screen (`04 38`, `04 72`), time (`04 28`), standby clock (`04 CB`) |
| `ff13.py` | what only the modified firmware knows: what it can do (`04 CC`), a wiring of the screen on trial (`04 CD`), a band for the microphone and the volume (`04 CE`) |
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

## Asking the keyboard something

- **One read for each request.** A second `GET_FEATURE` shifts the next block read by one packet, even when the first one gave `00`.
  Without an answer, send the request again; never read it again.
- **`FF` may mean "I did not look".** The main loop sometimes reads a frame an instant before it arrives: about once in 2000 times, more often
  after 2 s of silence. `protocol.close()` sends `04 02` once more in that case. The firmware takes `04 02` only when it has received
  everything, so this never makes a success of a failure. `ff13.py` tells the two apart by the signature `GK5A`.
- **An `FF` leaves something behind.** Reading it has the same effect as a second read. `protocol.settle()` ends that with a command that is
  accepted and whose answer is not read; without it, the next block read finds out by itself, 2.4 s later.

All this was seen on the emulated V1.17, and on the images made from it.

## The modified firmware

`ff13.discover(t, keyboard)` gives a `Base`, or `None`. It sends nothing unless `devices.may_have_clock(keyboard)`: a GK600 as MSI sells it
never gets `04 CC`, `04 CD` or `04 CE`. `base.abilities` holds the words of `ff13.ABILITIES`, read bit by bit.

```python
base = hw.ff13.discover(t, info)
trial = hw.ff13.Trial(base, 2)            # keeps the token and the wiring, that keep() and undo() must repeat
print(trial.start(t).left_s)              # 10.0, once the home screen is drawn. Then trial.keep(t) or trial.undo(t)

base.audio.update(t, mic=hw.ff13.MIC_ON, level=40, ttl_ms=2000, pin=True)      # every update says everything
base.audio.clear(t)
```

A microphone without `ttl_ms` stays on the screen for good if the panel dies or the keyboard goes wireless: give it 15 s and say it again
every 7 s. Nothing is drawn again when nothing changed.

A code of `hw.ANSWERED` means that the keyboard said no, properly: nothing is half done, and it needs no rest.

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
- **Something a keyboard may or may not be able to do**: a word in `devices.abilities()`, for the `needs` of the features. When only the
  modified firmware can say so, the word goes in `devices.LIVE`, with its name in `ff13.ABILITIES`: `"fw.audio"` is bit 5 of `04 CC`. Without
  that answer, no keyboard has it.
- **An error**: a code in `errors.py`, and its sentence (`e_` + code) in both languages, for each interface: in
  `panneau/web/index.html`, and in `gk600/app/fr.json` and `en.json`.

Checked by [`panneau/tests/test_hw.py`](../../panneau/tests/test_hw.py) (rules, data, errors, which keyboard),
[`test_ff13.py`](../../panneau/tests/test_ff13.py) (the modified firmware, the end of a transfer) and
[`test_reference.py`](../../panneau/tests/test_reference.py) (same bytes as before).
