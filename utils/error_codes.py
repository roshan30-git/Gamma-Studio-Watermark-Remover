"""Shared error codes for document processing.

These are internal codes used between processors and the web layer
to map low-level exceptions to user-friendly error messages.
"""

# Generic
UNKNOWN_ERROR = "UNKNOWN_ERROR"

# Input / content problems
UNSUPPORTED_FILE = "UNSUPPORTED_FILE"
PDF_ENCRYPTED = "ENCRYPTED_PDF"
PDF_CORRUPTED = "CORRUPTED_PDF"
PPTX_CORRUPTED = "CORRUPTED_PPTX"

# Output / filesystem problems
WRITE_ERROR = "WRITE_ERROR"

