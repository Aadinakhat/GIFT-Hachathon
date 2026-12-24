"""Data ingestion and validation package for AML Sentinel."""

from backend.ingestion.csv_reader import load_and_validate_csv

__all__ = ["load_and_validate_csv"]
