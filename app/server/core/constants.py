"""
Constants used throughout the file processing system.

This module defines configuration constants for data transformation operations,
particularly for flattening nested JSON structures into tabular format.
"""

# Delimiter used for flattening nested object fields
# Example: {"user": {"name": "Alice"}} becomes {"user__name": "Alice"}
NESTED_FIELD_DELIMITER = "__"

# Delimiter used for indexing array elements
# Example: {"tags": ["a", "b"]} becomes {"tags_0": "a", "tags_1": "b"}
ARRAY_INDEX_DELIMITER = "_"
