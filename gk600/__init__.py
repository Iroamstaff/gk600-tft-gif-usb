# SPDX-License-Identifier: MIT
"""gk600 - the panel, in layers. Each one only knows the ones below it:

    app -> features -> core -> hw

    hw          the keyboard: USB, commands, memory map, models
    core        what every feature needs once: the keyboard one operation at a time, what is waiting to be sent, how
                far a long write is, the screen's layers put together
    features    one folder for each feature. So far: the keyboard's settings and the standby clock
    app         the page. So far: what it shares (web/features.js, web/form.js)

What has not moved yet is in panneau/. The scripts of panneau/ and restauration/ keep their names and commands.

Nothing in this folder touches sys.path: the scripts do, before they import it."""
