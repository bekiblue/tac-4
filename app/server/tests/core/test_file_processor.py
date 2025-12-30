import pytest
import json
import pandas as pd
import sqlite3
import os
import io
from pathlib import Path
from unittest.mock import patch
from core.file_processor import (
    convert_csv_to_sqlite,
    convert_json_to_sqlite,
    convert_jsonl_to_sqlite,
    flatten_json_object,
    discover_jsonl_fields
)
from core.constants import NESTED_FIELD_DELIMITER, ARRAY_INDEX_DELIMITER


@pytest.fixture
def test_db():
    """Create an in-memory test database"""
    # Save the original sqlite3.connect
    original_connect = sqlite3.connect
    # Track connections to close them later
    connections = []

    def get_connection(*args, **kwargs):
        # Create a new connection each time using the original connect function
        conn = original_connect(':memory:')
        connections.append(conn)
        return conn

    # Patch the database connection to use our in-memory database
    with patch('core.file_processor.sqlite3.connect', side_effect=get_connection):
        yield None  # Don't yield a specific connection since we create multiple

    # Close all connections
    for conn in connections:
        try:
            conn.close()
        except:
            pass


@pytest.fixture
def test_assets_dir():
    """Get the path to test assets directory"""
    return Path(__file__).parent.parent / "assets"


class TestFileProcessor:
    
    def test_convert_csv_to_sqlite_success(self, test_db, test_assets_dir):
        # Load real CSV file
        csv_file = test_assets_dir / "test_users.csv"
        with open(csv_file, 'rb') as f:
            csv_data = f.read()
        
        table_name = "users"
        result = convert_csv_to_sqlite(csv_data, table_name)
        
        # Verify return structure
        assert result['table_name'] == table_name
        assert 'schema' in result
        assert 'row_count' in result
        assert 'sample_data' in result
        
        # Test the returned data
        assert result['row_count'] == 4  # 4 users in test file
        assert len(result['sample_data']) <= 5  # Should return up to 5 samples
        
        # Verify schema has expected columns (cleaned names)
        assert 'name' in result['schema']
        assert 'age' in result['schema'] 
        assert 'city' in result['schema']
        assert 'email' in result['schema']
        
        # Verify sample data structure and content
        john_data = next((item for item in result['sample_data'] if item['name'] == 'John Doe'), None)
        assert john_data is not None
        assert john_data['age'] == 25
        assert john_data['city'] == 'New York'
        assert john_data['email'] == 'john@example.com'
    
    def test_convert_csv_to_sqlite_column_cleaning(self, test_db, test_assets_dir):
        # Test column name cleaning with real file
        csv_file = test_assets_dir / "column_names.csv"
        with open(csv_file, 'rb') as f:
            csv_data = f.read()
        
        table_name = "test_users"
        result = convert_csv_to_sqlite(csv_data, table_name)
        
        # Verify columns were cleaned in the schema
        assert 'full_name' in result['schema']
        assert 'birth_date' in result['schema']
        assert 'email_address' in result['schema']
        assert 'phone_number' in result['schema']
        
        # Verify sample data has cleaned column names and actual content
        sample = result['sample_data'][0]
        assert 'full_name' in sample
        assert 'birth_date' in sample
        assert 'email_address' in sample
        assert sample['full_name'] == 'John Doe'
        assert sample['birth_date'] == '1990-01-15'
    
    def test_convert_csv_to_sqlite_with_inconsistent_data(self, test_db, test_assets_dir):
        # Test with CSV that has inconsistent row lengths - should raise error
        csv_file = test_assets_dir / "invalid.csv"
        with open(csv_file, 'rb') as f:
            csv_data = f.read()
        
        table_name = "inconsistent_table"
        
        # Pandas will fail on inconsistent CSV data
        with pytest.raises(Exception) as exc_info:
            convert_csv_to_sqlite(csv_data, table_name)
        
        assert "Error converting CSV to SQLite" in str(exc_info.value)
    
    def test_convert_json_to_sqlite_success(self, test_db, test_assets_dir):
        # Load real JSON file
        json_file = test_assets_dir / "test_products.json"
        with open(json_file, 'rb') as f:
            json_data = f.read()
        
        table_name = "products"
        result = convert_json_to_sqlite(json_data, table_name)
        
        # Verify return structure
        assert result['table_name'] == table_name
        assert 'schema' in result
        assert 'row_count' in result
        assert 'sample_data' in result
        
        # Test the returned data
        assert result['row_count'] == 3  # 3 products in test file
        assert len(result['sample_data']) == 3
        
        # Verify schema has expected columns
        assert 'id' in result['schema']
        assert 'name' in result['schema']
        assert 'price' in result['schema']
        assert 'category' in result['schema']
        assert 'in_stock' in result['schema']
        
        # Verify sample data structure and content
        laptop_data = next((item for item in result['sample_data'] if item['name'] == 'Laptop'), None)
        assert laptop_data is not None
        assert laptop_data['price'] == 999.99
        assert laptop_data['category'] == 'Electronics'
        assert laptop_data['in_stock'] == True
    
    def test_convert_json_to_sqlite_invalid_json(self):
        # Test with invalid JSON
        json_data = b'invalid json'
        table_name = "test_table"
        
        with pytest.raises(Exception) as exc_info:
            convert_json_to_sqlite(json_data, table_name)
        
        assert "Error converting JSON to SQLite" in str(exc_info.value)
    
    def test_convert_json_to_sqlite_not_array(self):
        # Test with JSON that's not an array
        json_data = b'{"name": "John", "age": 25}'
        table_name = "test_table"
        
        with pytest.raises(Exception) as exc_info:
            convert_json_to_sqlite(json_data, table_name)
        
        assert "JSON must be an array of objects" in str(exc_info.value)
    
    def test_convert_json_to_sqlite_empty_array(self):
        # Test with empty JSON array
        json_data = b'[]'
        table_name = "test_table"

        with pytest.raises(Exception) as exc_info:
            convert_json_to_sqlite(json_data, table_name)

        assert "JSON array is empty" in str(exc_info.value)


class TestFlattenJsonObject:
    """Tests for the flatten_json_object function."""

    def test_flat_object(self):
        """Test flattening an already flat object."""
        obj = {"name": "Alice", "age": 30}
        result = flatten_json_object(obj)
        assert result == {"name": "Alice", "age": 30}

    def test_nested_object(self):
        """Test flattening a nested object."""
        obj = {"user": {"name": "Alice", "age": 30}}
        result = flatten_json_object(obj)
        assert result == {
            f"user{NESTED_FIELD_DELIMITER}name": "Alice",
            f"user{NESTED_FIELD_DELIMITER}age": 30
        }

    def test_deeply_nested_object(self):
        """Test flattening a deeply nested object (3+ levels)."""
        obj = {
            "user": {
                "profile": {
                    "settings": {
                        "theme": "dark"
                    }
                }
            }
        }
        result = flatten_json_object(obj)
        expected_key = f"user{NESTED_FIELD_DELIMITER}profile{NESTED_FIELD_DELIMITER}settings{NESTED_FIELD_DELIMITER}theme"
        assert result == {expected_key: "dark"}

    def test_array_with_primitives(self):
        """Test flattening an array of primitive values."""
        obj = {"tags": ["electronics", "gadget", "mobile"]}
        result = flatten_json_object(obj)
        assert result == {
            f"tags{ARRAY_INDEX_DELIMITER}0": "electronics",
            f"tags{ARRAY_INDEX_DELIMITER}1": "gadget",
            f"tags{ARRAY_INDEX_DELIMITER}2": "mobile"
        }

    def test_array_with_objects(self):
        """Test flattening an array containing objects."""
        obj = {"items": [{"name": "Item1", "price": 10}, {"name": "Item2", "price": 20}]}
        result = flatten_json_object(obj)
        assert result == {
            f"items{ARRAY_INDEX_DELIMITER}0{NESTED_FIELD_DELIMITER}name": "Item1",
            f"items{ARRAY_INDEX_DELIMITER}0{NESTED_FIELD_DELIMITER}price": 10,
            f"items{ARRAY_INDEX_DELIMITER}1{NESTED_FIELD_DELIMITER}name": "Item2",
            f"items{ARRAY_INDEX_DELIMITER}1{NESTED_FIELD_DELIMITER}price": 20
        }

    def test_null_values(self):
        """Test flattening with null values."""
        obj = {"name": "Alice", "email": None, "profile": {"bio": None}}
        result = flatten_json_object(obj)
        assert result == {
            "name": "Alice",
            "email": None,
            f"profile{NESTED_FIELD_DELIMITER}bio": None
        }

    def test_empty_object(self):
        """Test flattening an empty object."""
        obj = {}
        result = flatten_json_object(obj)
        assert result == {}

    def test_empty_array(self):
        """Test flattening an object with an empty array."""
        obj = {"tags": []}
        result = flatten_json_object(obj)
        assert result == {}


class TestDiscoverJsonlFields:
    """Tests for the discover_jsonl_fields function."""

    def test_single_line_flat(self):
        """Test field discovery from a single flat JSON line."""
        jsonl_content = b'{"name": "Alice", "age": 30}'
        fields = discover_jsonl_fields(jsonl_content)
        assert fields == {"name", "age"}

    def test_schema_evolution(self):
        """Test field discovery across lines with different fields."""
        jsonl_content = b'{"id": 1, "name": "Alice"}\n{"id": 2, "email": "bob@example.com"}\n{"id": 3, "age": 30}'
        fields = discover_jsonl_fields(jsonl_content)
        assert fields == {"id", "name", "email", "age"}

    def test_nested_schema_evolution(self):
        """Test field discovery with different nested structures."""
        jsonl_content = b'{"user": {"name": "Alice"}}\n{"user": {"email": "bob@example.com"}}'
        fields = discover_jsonl_fields(jsonl_content)
        assert fields == {
            f"user{NESTED_FIELD_DELIMITER}name",
            f"user{NESTED_FIELD_DELIMITER}email"
        }

    def test_empty_lines_ignored(self):
        """Test that empty lines are ignored."""
        jsonl_content = b'{"id": 1}\n\n{"id": 2}\n\n\n{"id": 3}'
        fields = discover_jsonl_fields(jsonl_content)
        assert fields == {"id"}

    def test_invalid_json_line_skipped(self):
        """Test that invalid JSON lines are skipped."""
        jsonl_content = b'{"id": 1}\n{invalid json}\n{"id": 2}'
        fields = discover_jsonl_fields(jsonl_content)
        assert fields == {"id"}

    def test_empty_file(self):
        """Test field discovery from an empty file."""
        jsonl_content = b''
        fields = discover_jsonl_fields(jsonl_content)
        assert fields == set()


class TestConvertJsonlToSqlite:
    """Tests for the convert_jsonl_to_sqlite function."""

    def test_basic_jsonl_conversion(self, test_db):
        """Test basic JSONL to SQLite conversion."""
        jsonl_content = b'{"id": 1, "name": "Alice"}\n{"id": 2, "name": "Bob"}'
        result = convert_jsonl_to_sqlite(jsonl_content, "test_basic_jsonl")

        assert result['table_name'] == 'test_basic_jsonl'
        assert result['row_count'] == 2
        assert 'id' in result['schema']
        assert 'name' in result['schema']
        assert len(result['sample_data']) == 2

    def test_nested_object_conversion(self, test_db):
        """Test conversion with nested objects."""
        jsonl_content = b'{"id": 1, "user": {"name": "Alice", "age": 30}}'
        result = convert_jsonl_to_sqlite(jsonl_content, "test_nested_jsonl")

        assert result['table_name'] == 'test_nested_jsonl'
        expected_name_col = f"user{NESTED_FIELD_DELIMITER}name".lower()
        expected_age_col = f"user{NESTED_FIELD_DELIMITER}age".lower()
        assert expected_name_col in result['schema']
        assert expected_age_col in result['schema']

    def test_array_conversion(self, test_db):
        """Test conversion with arrays."""
        jsonl_content = b'{"product": "Widget", "tags": ["electronics", "gadget"]}'
        result = convert_jsonl_to_sqlite(jsonl_content, "test_arrays_jsonl")

        assert result['table_name'] == 'test_arrays_jsonl'
        expected_tag0 = f"tags{ARRAY_INDEX_DELIMITER}0".lower()
        expected_tag1 = f"tags{ARRAY_INDEX_DELIMITER}1".lower()
        assert expected_tag0 in result['schema']
        assert expected_tag1 in result['schema']

    def test_schema_evolution_conversion(self, test_db):
        """Test conversion with schema evolution (different fields per line)."""
        jsonl_content = b'{"id": 1, "name": "Alice"}\n{"id": 2, "email": "bob@example.com"}\n{"id": 3, "age": 30}'
        result = convert_jsonl_to_sqlite(jsonl_content, "test_evolution_jsonl")

        assert result['table_name'] == 'test_evolution_jsonl'
        assert result['row_count'] == 3
        # All fields should be present
        assert 'id' in result['schema']
        assert 'name' in result['schema']
        assert 'email' in result['schema']
        assert 'age' in result['schema']

    def test_empty_jsonl_file_error(self, test_db):
        """Test that empty JSONL file raises an error."""
        jsonl_content = b''
        with pytest.raises(Exception) as exc_info:
            convert_jsonl_to_sqlite(jsonl_content, "test_empty_jsonl")
        assert "empty" in str(exc_info.value).lower()

    def test_mixed_valid_invalid_json(self, test_db):
        """Test that valid lines are processed when some lines are invalid."""
        jsonl_content = b'{"id": 1, "name": "Alice"}\n{invalid json}\n{"id": 2, "name": "Bob"}'
        result = convert_jsonl_to_sqlite(jsonl_content, "test_mixed_jsonl")

        assert result['table_name'] == 'test_mixed_jsonl'
        assert result['row_count'] == 2  # Only valid lines

    def test_actual_test_files(self, test_db, test_assets_dir):
        """Test with actual test JSONL files."""
        # Test nested file
        nested_file = test_assets_dir / "test_nested.jsonl"
        with open(nested_file, 'rb') as f:
            nested_content = f.read()
        result_nested = convert_jsonl_to_sqlite(nested_content, "test_file_nested")
        assert result_nested['row_count'] == 3

        # Test arrays file
        arrays_file = test_assets_dir / "test_arrays.jsonl"
        with open(arrays_file, 'rb') as f:
            arrays_content = f.read()
        result_arrays = convert_jsonl_to_sqlite(arrays_content, "test_file_arrays")
        assert result_arrays['row_count'] == 3

        # Test schema evolution file
        evolution_file = test_assets_dir / "test_schema_evolution.jsonl"
        with open(evolution_file, 'rb') as f:
            evolution_content = f.read()
        result_evolution = convert_jsonl_to_sqlite(evolution_content, "test_file_evolution")
        assert result_evolution['row_count'] == 4
        # Verify all fields are discovered
        assert 'id' in result_evolution['schema']
        assert 'name' in result_evolution['schema']
        assert 'email' in result_evolution['schema']
        assert 'age' in result_evolution['schema']
        assert 'city' in result_evolution['schema']