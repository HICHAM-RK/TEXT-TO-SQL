"""Provider and data-source adapters."""

from text_to_sql_api.adapters.csv_duckdb import CsvDuckDBAdapter
from text_to_sql_api.adapters.local_csv_files import LocalCsvFileStore

__all__ = ["CsvDuckDBAdapter", "LocalCsvFileStore"]
