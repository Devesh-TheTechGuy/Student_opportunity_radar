"""Transaction-neutral database repositories.

Public functions flush their changes but never commit or close the caller's
session. The service/job layer owns transaction boundaries.
"""
