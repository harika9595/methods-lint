"""Built-in rules. Importing a rule module registers it."""

from .base import Rule, all_rules, register, select_rules
from . import cell_lines  # noqa: F401  (ML001)
from . import rrid  # noqa: F401  (ML002)
from . import rigor  # noqa: F401  (ML003)

__all__ = ["Rule", "all_rules", "register", "select_rules"]
