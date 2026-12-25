# SPDX-License-Identifier: MIT
"""gk600.core - the panel without its page and without its features: the keyboard one operation at a time, what is
waiting to be sent, how far a long write is. See README.md.

Rules (checked by panneau/tests/test_core.py): this package uses gk600.hw, the standard library and itself. It never
names a feature; session.py is the only file of the whole project that opens the keyboard for the panel."""

from .board import Board
from .errors import CODES, BadData, CoreError, TooLong, code_of
from .registry import Feature, Registry, changes
from .screen import BACKUP, Layer, assemble, origins, picture
from .session import Session
from .store import Store
from .tasks import Cancelled, Task

__all__ = ["BACKUP", "BadData", "Board", "CODES", "Cancelled", "CoreError", "Feature", "Layer", "Registry", "Session",
           "Store", "Task", "TooLong", "assemble", "changes", "code_of", "origins", "picture"]
