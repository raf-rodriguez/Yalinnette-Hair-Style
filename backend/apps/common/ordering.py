from django.db.models.functions import Collate, Lower


def alphabetical(field: str = "name"):
    """Spanish A→Z, ignoring case. The ICU collation makes accented names sort the same on every server."""
    return Collate(Lower(field), "es-x-icu")
