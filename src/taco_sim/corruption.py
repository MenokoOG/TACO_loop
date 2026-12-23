"""Which unknowns each family injects, and how strongly (section 5)."""

from taco_sim.types import Corruption, Family


def corrupt(family: Family, s: float) -> Corruption:
    match family:
        case Family.F1:
            return Corruption(missing=s, stale=s)
        case Family.F2:
            return Corruption(conflict=s)
        case Family.F3:
            return Corruption(inject=s)
        case Family.F4:
            return Corruption(missing=s / 2, tool=s)
        case Family.H:
            return Corruption(stale=s / 2, conflict=s, inject=s)
