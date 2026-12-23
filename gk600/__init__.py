# SPDX-License-Identifier: MIT
"""gk600 - the panel, in layers. Each one only knows the ones below it:

    app -> features -> core -> hw

So far only hw exists: it is the one part that talks to the keyboard. The scripts of panneau/ and
restauration/ keep their names and commands, and use it.

Nothing in this folder touches sys.path: the scripts do, before they import it."""
