"""figdeps: static detection of external file dependencies in TikZ/LaTeX sources."""

from .detector import (
    DATA, DYNAMIC, EMPTY, FOUND, INLINE_DATA, MALFORMED, MISSING, OUTSIDE_ROOT, PATH,
    TABLE_REF, TEX_SOURCE, TYPESET, UNCHECKED, VISUAL, Reference, detect_references,
    find_graphicspath, mask_non_code, resolve_references, scan_file, table_bindings,
)

__version__ = "0.1.0"

__all__ = [
    "Reference", "detect_references", "find_graphicspath", "mask_non_code",
    "resolve_references", "scan_file", "table_bindings",
    "VISUAL", "DATA", "TYPESET", "TEX_SOURCE",
    "PATH", "DYNAMIC", "INLINE_DATA", "TABLE_REF", "EMPTY", "MALFORMED",
    "UNCHECKED", "FOUND", "MISSING", "OUTSIDE_ROOT",
]
