# Allowed status steps (SPEC §5, §8). Lost / disqualified use Odoo's "Lost" action, not stages.
LEAD_NEXT = {
    "new": ("qualified",),
    "qualified": ("survey_scheduled",),
    "survey_scheduled": ("surveyed",),
    "surveyed": ("quoted",),
    "quoted": ("negotiation", "won"),
    "negotiation": ("won",),
}

PROJECT_NEXT = {
    "created": ("material_prep",),
    "material_prep": ("in_progress",),
    "in_progress": ("bast_signed",),
    "bast_signed": ("invoiced",),
    "invoiced": ("closed",),
}


def can_move(flow, old, new):
    return old == new or new in flow.get(old, ())


def overdue_days(start, end, target_days):
    """BR-PRJ-3: calendar days, start and end both counted. end = BAST date, or today if not finished."""
    if not start or not target_days:
        return 0
    return max(0, (end - start).days + 1 - target_days)

SERVICE_TYPES = [("installation", "Installation"), ("maintenance", "Maintenance"), ("repair", "Repair"),
                 ("procurement", "Procurement"), ("other", "Other")]
