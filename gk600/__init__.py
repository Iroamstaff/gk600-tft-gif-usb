# SPDX-License-Identifier: MIT
"""gk600 - the panel, in layers. Each one only knows the ones below it:

    app -> features -> core -> hw

    hw          the keyboard: USB, commands, memory map, models
    core        what every feature needs once: the keyboard one operation at a time, what is waiting to be sent, how
                far a long write is, the screen's layers put together
    features    one folder for each of the twelve features: the keyboard's settings, what its keys do (the main layer, the
                Fn one), the macros they can play, its lighting and the colours of its keys, the standby clock, the GIF,
                the themes, the user's own home picture and boot animation, the microphone and the volume of the PC
    app         the page, that opens by default, and what goes over several features: the draft of the screen, the profiles,
                the files of the gallery that are on this PC, what is asked of Windows, the panel without its window

panneau/ has the server (gk600_panel.py), its launcher, the older page (web/index.html, at /?ui=1) and most of the tests. The
scripts of panneau/ and restauration/ keep their names and commands.

Nothing in this folder touches sys.path: the scripts do, before they import it."""
