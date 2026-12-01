"""Command-line entry point for the ecommerce funnel."""

import argparse
from pathlib import Path

import duckdb

from . import analyze, write_report
