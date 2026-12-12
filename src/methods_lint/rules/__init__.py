"""Built-in rules. Importing a rule module registers it."""

from .base import Rule, all_rules, register, select_rules
from . import cell_lines  # noqa: F401  (ML001)

__all__ = ["Rule", "all_rules", "register", "select_rules"]
