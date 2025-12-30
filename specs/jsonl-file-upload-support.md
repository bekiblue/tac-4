# Feature: JSONL File Upload Support

## Feature Description
Add support for uploading JSONL (JSON Lines) files to the application. JSONL files contain one JSON object per line and are commonly used for streaming data, log files, and large datasets. The feature will parse JSONL files, analyze the entire file to discover all possible fields (including nested objects and arrays), flatten nested structures using a configurable delimiter, and create a single SQLite table just like the existing CSV and JSON upload functionality.

## User Story
As a data analyst
I want to upload JSONL files containing structured data with nested objects and arrays
So that I can query the data using natural language without having to manually flatten or transform it

## Problem Statement
Currently, the application only supports CSV and JSON file uploads. Many modern data sources (APIs, logs, streaming data) provide data in JSONL format where each line is a separate JSON object. Users cannot upload these files and must manually convert them to supported formats. Additionally, JSON/JSONL files often contain nested objects and arrays that need to be flattened for tabular analysis.

## Solution Statement
Extend the file upload system to support JSONL files by:
1. Adding a new JSONL converter function that reads line-by-line JSON
2. Implementing a field discovery algorithm that scans the entire file to find all possible fields (handling schema evolution)
3. Flattening nested objects using double underscore (`__`) as a delimiter (e.g., `user.name` becomes `user__name`)
4. Handling arrays by using underscore with index notation (e.g., `tags[0]` becomes `tags_0`)
5. Storing the delimiter in a constants file for easy configuration
6. Using only Python standard library (json, io) - no new dependencies
7. Updating the UI to indicate JSONL support
8. Creating test JSONL files for validation

## Relevant Files
Use these files to implement the feature:

- `app/server/core/file_processor.py` (lines 1-174)
  - Contains existing CSV and JSON conversion functions
  - Implements table name sanitization and column cleaning
  - Uses pandas for data manipulation and SQLite for storage
  - Will add new `convert_jsonl_to_sqlite()` function here

- `app/server/server.py` (lines 72-109 - upload endpoint)
  - Contains the `/api/upload` endpoint
  - Validates file types and routes to appropriate converter
  - Will update file type validation to include `.jsonl`
  - Will add routing logic for JSONL files

- `app/client/index.html` (lines 79-82 - file upload UI)
  - Contains the file upload drop zone HTML
  - Shows supported file types to users
  - Will update text to mention `.jsonl` support
  - Will update file input `accept` attribute

- `app/client/src/main.ts` (lines 54-106 - upload handler)
  - Contains client-side file upload logic
  - Handles drag-and-drop and file selection
  - No changes needed (automatically supports new extensions)

- `app/client/src/api/client.ts` (lines 38-46 - API client)
  - Contains `uploadFile()` API method
  - No changes needed (extension-agnostic)

- `README.md` (lines 8, 80, 86, 138)
  - Documents supported file types
  - Will update to mention `.jsonl` in feature list and usage instructions

### New Files

- `app/server/core/constants.py`
  - New file to store configuration constants
  - Will define `NESTED_FIELD_DELIMITER = "__"`
  - Will define `ARRAY_INDEX_DELIMITER = "_"`
  - Centralizes configuration for easy updates

- `app/server/tests/assets/test_nested.jsonl`
  - Test file with nested objects
  - Example: `{"user": {"name": "Alice", "address": {"city": "NYC"}}}`
  - Tests multi-level nesting and field flattening

- `app/server/tests/assets/test_arrays.jsonl`
  - Test file with arrays
  - Example: `{"product": "Widget", "tags": ["electronics", "gadget"], "prices": [10, 20]}`
  - Tests array handling with index notation

- `app/server/tests/assets/test_schema_evolution.jsonl`
  - Test file where different lines have different fields
  - Line 1: `{"id": 1, "name": "Alice"}`
  - Line 2: `{"id": 2, "name": "Bob", "email": "bob@example.com"}`
  - Line 3: `{"id": 3, "age": 30}`
  - Tests field discovery across entire file

- `app/server/tests/core/test_file_processor.py`
  - New test file for file processor functions
  - Will contain tests for JSONL conversion
  - Will test nested object flattening
  - Will test array handling
  - Will test schema evolution
  - Will test edge cases (empty lines, invalid JSON, mixed types)

## Implementation Plan

### Phase 1: Foundation
Create the constants file and helper functions for field discovery and flattening. This establishes the core logic that will be reused across the JSONL processing pipeline. Implement comprehensive field scanning that handles nested objects, arrays, and schema evolution where different JSONL lines may have different fields.

### Phase 2: Core Implementation
Implement the JSONL converter function in `file_processor.py` that reads line-by-line, discovers all fields by scanning the entire file first, flattens nested structures, converts to pandas DataFrame, and stores in SQLite. Ensure it follows the same patterns as existing CSV/JSON converters for consistency.

### Phase 3: Integration
Wire up the JSONL converter to the upload endpoint, update the client UI to show JSONL support, create comprehensive test files, and update documentation. Ensure the feature integrates seamlessly with existing upload, query, and schema management functionality.

## Step by Step Tasks
IMPORTANT: Execute every step in order, top to bottom.

### 1. Create Constants File
- Create `app/server/core/constants.py` with delimiter configuration
- Define `NESTED_FIELD_DELIMITER = "__"` for nested object fields
- Define `ARRAY_INDEX_DELIMITER = "_"` for array element indexing
- Add docstrings explaining the purpose of each constant
- Import and use these constants throughout the implementation

### 2. Implement Field Discovery Helper
- In `app/server/core/file_processor.py`, add `discover_jsonl_fields()` function
- Accept file content (bytes) as input
- Read file line-by-line, parsing each line as JSON
- Recursively traverse each object to discover all possible fields
- Track field paths for nested objects (e.g., `user.name` -> `user__name`)
- Track array indices for lists (e.g., `tags[0]` -> `tags_0`)
- Return a set of all unique flattened field names found across all lines
- Handle edge cases: empty lines, invalid JSON lines (skip with warning), null values

### 3. Implement Object Flattening Helper
- In `app/server/core/file_processor.py`, add `flatten_json_object()` function
- Accept a JSON object (dict) and return flattened dict
- Recursively process nested dictionaries using `NESTED_FIELD_DELIMITER`
- Process lists/arrays using `ARRAY_INDEX_DELIMITER` with index notation
- Handle primitive values (strings, numbers, booleans, null) directly
- Convert all values to appropriate Python types for pandas
- Example: `{"user": {"name": "Alice"}}` -> `{"user__name": "Alice"}`
- Example: `{"tags": ["a", "b"]}` -> `{"tags_0": "a", "tags_1": "b"}`

### 4. Implement JSONL Converter Function
- In `app/server/core/file_processor.py`, add `convert_jsonl_to_sqlite()` function
- Follow the same structure as `convert_json_to_sqlite()` and `convert_csv_to_sqlite()`
- Sanitize table name using existing `sanitize_table_name()` function
- Parse JSONL content line-by-line (handle empty lines and invalid JSON gracefully)
- Call `discover_jsonl_fields()` to get all possible fields by scanning entire file
- Flatten each object using `flatten_json_object()`
- Create a list of dicts with all discovered fields (fill missing fields with None)
- Convert to pandas DataFrame
- Clean column names using existing pattern (lowercase, replace spaces/hyphens)
- Write to SQLite using `df.to_sql()` with `if_exists='replace'`
- Get schema, sample data, and row count using existing safe query execution patterns
- Return same dict structure as other converters (table_name, schema, row_count, sample_data)
- Raise clear exceptions for errors (empty file, invalid format, etc.)

### 5. Update Upload Endpoint
- In `app/server/server.py`, update the `upload_file()` endpoint (line 77)
- Change file type validation from `filename.endswith(('.csv', '.json'))` to include `.jsonl`
- Add routing logic for `.jsonl` files to call `convert_jsonl_to_sqlite()`
- Update the if/elif chain: if csv → csv converter, elif json → json converter, elif jsonl → jsonl converter
- Ensure error handling covers all three file types
- Test that the endpoint properly routes JSONL files

### 6. Update Client UI - HTML
- In `app/client/index.html`, update the drop zone text (line 80)
- Change from "Drag and drop .csv or .json files here" to "Drag and drop .csv, .json, or .jsonl files here"
- Update the file input accept attribute (line 81)
- Change `accept=".csv,.json"` to `accept=".csv,.json,.jsonl"`

### 7. Update Documentation
- In `README.md`, update the features section (line 8)
- Change "Drag-and-drop file upload (.csv and .json)" to include .jsonl
- Update the Usage section (line 86) to mention .jsonl files
- Update API endpoints documentation (line 138) if needed
- Ensure all references to supported formats include JSONL

### 8. Create Test JSONL Files
- Create `app/server/tests/assets/test_nested.jsonl` with nested object examples
  - Line 1: User with nested address (city, state, zip)
  - Line 2: User with nested profile (bio, avatar_url)
  - Line 3: User with deeply nested preferences (theme.colors.primary)
- Create `app/server/tests/assets/test_arrays.jsonl` with array examples
  - Line 1: Product with tags array and prices array
  - Line 2: Order with items array (each item is an object)
  - Line 3: Record with mixed arrays (strings, numbers, nested objects)
- Create `app/server/tests/assets/test_schema_evolution.jsonl` with varying fields
  - Lines with different combinations of fields to test field discovery
  - Some lines missing fields that others have
  - Tests that all fields are discovered across entire file scan

### 9. Create Unit Tests
- Create `app/server/tests/core/test_file_processor.py` if it doesn't exist
- Import the new JSONL functions and test assets
- Test `flatten_json_object()`:
  - Test basic nested object flattening
  - Test array handling with indices
  - Test deeply nested structures (3+ levels)
  - Test edge cases (empty objects, null values, mixed types)
- Test `discover_jsonl_fields()`:
  - Test field discovery across multiple lines
  - Test schema evolution (different fields per line)
  - Test handling of invalid JSON lines
  - Test empty file
- Test `convert_jsonl_to_sqlite()`:
  - Test successful conversion with test files
  - Test table creation and schema generation
  - Test row count and sample data
  - Test column name cleaning
  - Test error handling (invalid format, empty file)

### 10. Create Integration Tests
- In the same test file, add integration tests
- Test full upload flow: JSONL file → SQLite table → query results
- Test that flattened fields can be queried correctly
- Test that array indices are queryable (e.g., "Show all products where tags_0 = 'electronics'")
- Test file upload with same name overwrites existing table
- Test JSONL upload doesn't break existing CSV/JSON functionality

### 11. Test Edge Cases
- Add tests for edge cases:
  - Empty JSONL file (should raise error)
  - File with only whitespace or empty lines (should skip and process valid lines)
  - File with some invalid JSON lines (should skip invalid, process valid)
  - File with inconsistent nesting depth (some objects nested, some flat)
  - File with very large arrays (100+ elements)
  - File with special characters in field names (test sanitization)
  - File with SQL keywords as field names (test security validation)
  - File with null values in nested objects and arrays

### 12. Manual Testing
- Start the application with `./scripts/start.sh`
- Upload each test JSONL file through the UI
- Verify table creation and schema display
- Test natural language queries on flattened fields
- Test queries on array indices
- Verify that nested field delimiter is working correctly
- Test drag-and-drop functionality with JSONL files
- Test browse button file selection with JSONL files
- Verify error messages for invalid JSONL files

### 13. Run Validation Commands
- Execute all validation commands listed below
- Fix any failing tests or regressions
- Ensure zero errors before considering the feature complete

## Testing Strategy

### Unit Tests
- **Field Discovery Tests**: Verify `discover_jsonl_fields()` correctly identifies all fields across multiple JSONL lines with varying schemas
- **Flattening Tests**: Verify `flatten_json_object()` correctly flattens nested objects and arrays using proper delimiters
- **Conversion Tests**: Verify `convert_jsonl_to_sqlite()` successfully creates tables with correct schema and data
- **Column Cleaning Tests**: Verify column names are cleaned consistently with CSV/JSON behavior
- **Error Handling Tests**: Verify proper exceptions for invalid input (empty file, malformed JSON, wrong format)

### Integration Tests
- **End-to-End Upload Tests**: Upload JSONL files through the endpoint and verify database state
- **Query Tests**: Execute SQL queries on flattened fields and verify results
- **Backward Compatibility Tests**: Ensure CSV and JSON uploads still work correctly
- **File Overwrite Tests**: Upload JSONL with same name and verify table replacement
- **Schema Display Tests**: Verify UI correctly displays schema for JSONL-derived tables

### Edge Cases
- **Empty File**: JSONL file with no content should raise clear error
- **Invalid JSON Lines**: File with mix of valid and invalid JSON lines should skip invalid and process valid
- **Schema Evolution**: Different lines with different fields should discover all fields
- **Deep Nesting**: Objects nested 5+ levels deep should flatten correctly
- **Large Arrays**: Arrays with 100+ elements should handle indices correctly
- **Null Values**: Null values in nested objects should convert to None in DataFrame
- **Special Characters**: Field names with spaces, hyphens, special chars should sanitize properly
- **Empty Objects/Arrays**: Empty nested objects `{}` and arrays `[]` should not cause errors
- **Mixed Types**: Same field with different types across lines (e.g., string vs number) should handle pandas type inference
- **Unicode Content**: JSONL with unicode characters should parse correctly (UTF-8)

## Acceptance Criteria
- [ ] JSONL files can be uploaded through the UI (drag-and-drop and file browser)
- [ ] UI displays ".jsonl" as a supported file type in the upload modal
- [ ] File input accepts `.jsonl` extension
- [ ] JSONL files are parsed line-by-line with one JSON object per line
- [ ] Entire JSONL file is scanned to discover all possible fields (schema evolution)
- [ ] Nested objects are flattened using `__` delimiter (e.g., `user__name`)
- [ ] Arrays are flattened using `_` with index notation (e.g., `tags_0`, `tags_1`)
- [ ] Delimiters are stored in `core/constants.py` and can be easily changed
- [ ] Only Python standard library is used (no new dependencies added)
- [ ] One JSONL file generates one SQLite table (same as CSV/JSON)
- [ ] Table names are sanitized using existing `sanitize_table_name()` function
- [ ] Column names are cleaned consistently with CSV/JSON behavior
- [ ] Upload response includes table_name, schema, row_count, and sample_data
- [ ] Flattened fields can be queried using natural language
- [ ] Array indices can be queried (e.g., "show where tags_0 equals 'electronics'")
- [ ] README.md is updated to mention JSONL support
- [ ] At least 3 test JSONL files are created in `tests/assets/` directory
- [ ] Unit tests cover field discovery, flattening, and conversion functions
- [ ] Integration tests verify end-to-end upload and query functionality
- [ ] Edge case tests verify handling of invalid input and schema evolution
- [ ] All existing tests continue to pass (zero regressions)
- [ ] Manual testing confirms UI and functionality work correctly

## Validation Commands
Execute every command to validate the feature works correctly with zero regressions.

- `cd app/server && uv run pytest` - Run all server tests to validate zero regressions
- `cd app/server && uv run pytest tests/core/test_file_processor.py -v` - Run file processor tests including new JSONL tests
- `cd app/server && uv run pytest tests/core/test_file_processor.py::test_flatten_json_object -v` - Test object flattening
- `cd app/server && uv run pytest tests/core/test_file_processor.py::test_discover_jsonl_fields -v` - Test field discovery
- `cd app/server && uv run pytest tests/core/test_file_processor.py::test_convert_jsonl_to_sqlite -v` - Test JSONL conversion
- `./scripts/start.sh` - Start the application and perform manual testing:
  - Upload `test_nested.jsonl` and verify nested fields are flattened with `__` delimiter
  - Upload `test_arrays.jsonl` and verify arrays are indexed with `_N` notation
  - Upload `test_schema_evolution.jsonl` and verify all fields from all lines are discovered
  - Query flattened fields: "Show all records where user__name equals 'Alice'"
  - Query array indices: "Show products where tags_0 equals 'electronics'"
  - Verify existing CSV and JSON uploads still work correctly

## Notes
- **No New Dependencies**: Implementation uses only Python standard library (`json`, `io`, `typing`) and existing dependencies (`pandas`, `sqlite3`)
- **Consistent Patterns**: JSONL converter follows the same structure as existing CSV/JSON converters for maintainability
- **Security**: Table and column name sanitization applies to JSONL just like CSV/JSON, preventing SQL injection
- **Pandas Type Inference**: When a field has different types across lines (e.g., string vs number), pandas will infer an appropriate common type (usually object/string)
- **Field Discovery Performance**: For very large JSONL files, field discovery requires scanning the entire file twice (once for field discovery, once for data processing). This is acceptable for the use case and ensures all fields are captured.
- **Array Size Limits**: No explicit limit on array size, but very large arrays (1000+ elements) will create many columns. Consider documenting this limitation.
- **Nested Object Depth**: No explicit limit on nesting depth, but extremely deep nesting (10+ levels) may create very long column names
- **Future Enhancements**:
  - Consider adding a max array index limit configuration
  - Consider adding a max nesting depth configuration
  - Consider adding option to not flatten (store as JSON strings)
  - Consider adding streaming mode for very large files (chunked processing)
- **Line-by-Line Parsing**: Unlike JSON which requires loading entire file into memory, JSONL parsing is memory-efficient as it processes line-by-line
- **Column Order**: The order of columns in the resulting table may not be deterministic when fields are discovered from multiple lines. This is acceptable for the use case.
