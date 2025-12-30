import json
import pandas as pd
import sqlite3
import io
import re
from typing import Dict, Any, List, Set
from .sql_security import (
    execute_query_safely,
    validate_identifier,
    SQLSecurityError
)
from .constants import NESTED_FIELD_DELIMITER, ARRAY_INDEX_DELIMITER

def sanitize_table_name(table_name: str) -> str:
    """
    Sanitize table name for SQLite by removing/replacing bad characters
    and validating against SQL injection
    """
    # Remove file extension if present
    if '.' in table_name:
        table_name = table_name.rsplit('.', 1)[0]
    
    # Replace bad characters with underscores
    sanitized = re.sub(r'[^a-zA-Z0-9_]', '_', table_name)
    
    # Ensure it starts with a letter or underscore
    if sanitized and not sanitized[0].isalpha() and sanitized[0] != '_':
        sanitized = '_' + sanitized
    
    # Ensure it's not empty
    if not sanitized:
        sanitized = 'table'
    
    # Validate the sanitized name
    try:
        validate_identifier(sanitized, "table")
    except SQLSecurityError:
        # If validation fails, use a safe default
        sanitized = f"table_{hash(table_name) % 100000}"
    
    return sanitized

def convert_csv_to_sqlite(csv_content: bytes, table_name: str) -> Dict[str, Any]:
    """
    Convert CSV file content to SQLite table
    """
    try:
        # Sanitize table name
        table_name = sanitize_table_name(table_name)
        
        # Read CSV into pandas DataFrame
        df = pd.read_csv(io.BytesIO(csv_content))
        
        # Clean column names
        df.columns = [col.lower().replace(' ', '_').replace('-', '_') for col in df.columns]
        
        # Connect to SQLite database
        conn = sqlite3.connect("db/database.db")
        
        # Write DataFrame to SQLite
        df.to_sql(table_name, conn, if_exists='replace', index=False)
        
        # Get schema information using safe query execution
        cursor_info = execute_query_safely(
            conn,
            "PRAGMA table_info({table})",
            identifier_params={'table': table_name}
        )
        columns_info = cursor_info.fetchall()
        
        schema = {}
        for col in columns_info:
            schema[col[1]] = col[2]  # column_name: data_type
        
        # Get sample data using safe query execution
        cursor_sample = execute_query_safely(
            conn,
            "SELECT * FROM {table} LIMIT 5",
            identifier_params={'table': table_name}
        )
        sample_rows = cursor_sample.fetchall()
        column_names = [col[1] for col in columns_info]
        sample_data = [dict(zip(column_names, row)) for row in sample_rows]
        
        # Get row count using safe query execution
        cursor_count = execute_query_safely(
            conn,
            "SELECT COUNT(*) FROM {table}",
            identifier_params={'table': table_name}
        )
        row_count = cursor_count.fetchone()[0]
        
        conn.close()
        
        return {
            'table_name': table_name,
            'schema': schema,
            'row_count': row_count,
            'sample_data': sample_data
        }
        
    except Exception as e:
        raise Exception(f"Error converting CSV to SQLite: {str(e)}")

def convert_json_to_sqlite(json_content: bytes, table_name: str) -> Dict[str, Any]:
    """
    Convert JSON file content to SQLite table
    """
    try:
        # Sanitize table name
        table_name = sanitize_table_name(table_name)
        
        # Parse JSON
        data = json.loads(json_content.decode('utf-8'))
        
        # Ensure it's a list of objects
        if not isinstance(data, list):
            raise ValueError("JSON must be an array of objects")
        
        if not data:
            raise ValueError("JSON array is empty")
        
        # Convert to pandas DataFrame
        df = pd.DataFrame(data)
        
        # Clean column names
        df.columns = [col.lower().replace(' ', '_').replace('-', '_') for col in df.columns]
        
        # Connect to SQLite database
        conn = sqlite3.connect("db/database.db")
        
        # Write DataFrame to SQLite
        df.to_sql(table_name, conn, if_exists='replace', index=False)
        
        # Get schema information using safe query execution
        cursor_info = execute_query_safely(
            conn,
            "PRAGMA table_info({table})",
            identifier_params={'table': table_name}
        )
        columns_info = cursor_info.fetchall()
        
        schema = {}
        for col in columns_info:
            schema[col[1]] = col[2]  # column_name: data_type
        
        # Get sample data using safe query execution
        cursor_sample = execute_query_safely(
            conn,
            "SELECT * FROM {table} LIMIT 5",
            identifier_params={'table': table_name}
        )
        sample_rows = cursor_sample.fetchall()
        column_names = [col[1] for col in columns_info]
        sample_data = [dict(zip(column_names, row)) for row in sample_rows]
        
        # Get row count using safe query execution
        cursor_count = execute_query_safely(
            conn,
            "SELECT COUNT(*) FROM {table}",
            identifier_params={'table': table_name}
        )
        row_count = cursor_count.fetchone()[0]
        
        conn.close()
        
        return {
            'table_name': table_name,
            'schema': schema,
            'row_count': row_count,
            'sample_data': sample_data
        }
        
    except Exception as e:
        raise Exception(f"Error converting JSON to SQLite: {str(e)}")

def flatten_json_object(obj: Any, parent_key: str = '', sep: str = NESTED_FIELD_DELIMITER) -> Dict[str, Any]:
    """
    Recursively flatten a nested JSON object into a flat dictionary.

    Nested objects use NESTED_FIELD_DELIMITER (e.g., user.name -> user__name)
    Arrays use ARRAY_INDEX_DELIMITER with index notation (e.g., tags[0] -> tags_0)

    Args:
        obj: The object to flatten (dict, list, or primitive)
        parent_key: The parent key path for nested structures
        sep: The separator for nested keys (defaults to NESTED_FIELD_DELIMITER)

    Returns:
        A flattened dictionary with all nested structures expanded
    """
    items = []

    if isinstance(obj, dict):
        for key, value in obj.items():
            new_key = f"{parent_key}{sep}{key}" if parent_key else key
            if isinstance(value, (dict, list)):
                items.extend(flatten_json_object(value, new_key, sep).items())
            else:
                items.append((new_key, value))
    elif isinstance(obj, list):
        for i, value in enumerate(obj):
            new_key = f"{parent_key}{ARRAY_INDEX_DELIMITER}{i}"
            if isinstance(value, (dict, list)):
                items.extend(flatten_json_object(value, new_key, sep).items())
            else:
                items.append((new_key, value))
    else:
        # Primitive value
        items.append((parent_key, obj))

    return dict(items)

def discover_jsonl_fields(jsonl_content: bytes) -> Set[str]:
    """
    Discover all possible fields in a JSONL file by scanning all lines.

    This function reads the entire JSONL file line-by-line, flattens each object,
    and collects all unique field names. This handles schema evolution where
    different lines may have different fields.

    Args:
        jsonl_content: The JSONL file content as bytes

    Returns:
        A set of all unique flattened field names found across all lines
    """
    fields = set()
    content = jsonl_content.decode('utf-8')

    for line_num, line in enumerate(content.strip().split('\n'), 1):
        line = line.strip()
        if not line:
            continue

        try:
            obj = json.loads(line)
            flattened = flatten_json_object(obj)
            fields.update(flattened.keys())
        except json.JSONDecodeError as e:
            # Skip invalid JSON lines with a warning
            print(f"Warning: Skipping invalid JSON on line {line_num}: {e}")
            continue

    return fields

def convert_jsonl_to_sqlite(jsonl_content: bytes, table_name: str) -> Dict[str, Any]:
    """
    Convert JSONL file content to SQLite table.

    JSONL (JSON Lines) format contains one JSON object per line. This function:
    1. Scans the entire file to discover all possible fields (handles schema evolution)
    2. Flattens nested objects and arrays using configured delimiters
    3. Creates a pandas DataFrame with all discovered fields
    4. Writes to SQLite database

    Args:
        jsonl_content: The JSONL file content as bytes
        table_name: The desired table name

    Returns:
        Dictionary containing table_name, schema, row_count, and sample_data
    """
    try:
        # Sanitize table name
        table_name = sanitize_table_name(table_name)

        # Discover all fields by scanning entire file
        all_fields = discover_jsonl_fields(jsonl_content)

        if not all_fields:
            raise ValueError("JSONL file is empty or contains no valid JSON objects")

        # Parse JSONL and flatten each object
        content = jsonl_content.decode('utf-8')
        records = []

        for line in content.strip().split('\n'):
            line = line.strip()
            if not line:
                continue

            try:
                obj = json.loads(line)
                flattened = flatten_json_object(obj)

                # Create record with all fields, filling missing ones with None
                record = {field: flattened.get(field, None) for field in all_fields}
                records.append(record)
            except json.JSONDecodeError:
                # Skip invalid lines (already warned in discover_jsonl_fields)
                continue

        if not records:
            raise ValueError("No valid JSON objects found in JSONL file")

        # Convert to pandas DataFrame
        df = pd.DataFrame(records)

        # Clean column names (consistent with CSV/JSON converters)
        df.columns = [col.lower().replace(' ', '_').replace('-', '_') for col in df.columns]

        # Connect to SQLite database
        conn = sqlite3.connect("db/database.db")

        # Write DataFrame to SQLite
        df.to_sql(table_name, conn, if_exists='replace', index=False)

        # Get schema information using safe query execution
        cursor_info = execute_query_safely(
            conn,
            "PRAGMA table_info({table})",
            identifier_params={'table': table_name}
        )
        columns_info = cursor_info.fetchall()

        schema = {}
        for col in columns_info:
            schema[col[1]] = col[2]  # column_name: data_type

        # Get sample data using safe query execution
        cursor_sample = execute_query_safely(
            conn,
            "SELECT * FROM {table} LIMIT 5",
            identifier_params={'table': table_name}
        )
        sample_rows = cursor_sample.fetchall()
        column_names = [col[1] for col in columns_info]
        sample_data = [dict(zip(column_names, row)) for row in sample_rows]

        # Get row count using safe query execution
        cursor_count = execute_query_safely(
            conn,
            "SELECT COUNT(*) FROM {table}",
            identifier_params={'table': table_name}
        )
        row_count = cursor_count.fetchone()[0]

        conn.close()

        return {
            'table_name': table_name,
            'schema': schema,
            'row_count': row_count,
            'sample_data': sample_data
        }

    except Exception as e:
        raise Exception(f"Error converting JSONL to SQLite: {str(e)}")