"""Spreadsheet safety: neutralise formula injection (CSV/XLSX injection)."""
_DANGEROUS = ("=", "+", "-", "@", "\t", "\r", "\n")


def safe_cell(value):
    if isinstance(value, str) and value.startswith(_DANGEROUS):
        return "'" + value
    return value
