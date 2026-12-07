"""Публичный API пакета hh_parser."""
from .fetcher import FetcherConfig, HHFetcher
from .pipeline import build_dataset, save_to_csv, save_to_json
from .preprocessor import lemmatize, normalize_skills, parse_salary, raw_to_clean, strip_html
from .runner import ParseResult, load_parsed, run_parser, to_pandas
from .schemes import Vacancy

__all__ = [
    "FetcherConfig",
    "HHFetcher",
    "ParseResult",
    "Vacancy",
    "build_dataset",
    "lemmatize",
    "load_parsed",
    "normalize_skills",
    "parse_salary",
    "raw_to_clean",
    "run_parser",
    "save_to_csv",
    "save_to_json",
    "strip_html",
    "to_pandas",
]