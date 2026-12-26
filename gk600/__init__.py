# SPDX-License-Identifier: MIT
"""gk600 - the panel, in layers. Each one only knows the ones below it:

    app -> features -> core -> hw

    hw          the keyboard: USB, commands, memory map, models
    core        what every feature needs once: the keyboard one operation at a time, what is waiting to be sent, how
                far a long write is, the screen's layers put together
    features    one folder for each feature. So far: the keyboard's settings, what its keys do (the main layer, the Fn one),
                the macros they can play, its lighting and the colours of its keys, the standby clock, the GIF, the
                themes, the user's own home picture and boot animation
    app         the page. So far: the new interface (/?ui=4), built part by part, and what both interfaces share. The
                older one, that opens by default, is panneau/web/index.html

What has not moved yet is in panneau/. The scripts of panneau/ and restauration/ keep their names and commands.

Nothing in this folder touches sys.path: the scripts do, before they import it."""
