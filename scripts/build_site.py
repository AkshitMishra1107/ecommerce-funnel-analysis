"""Build an offline-friendly dashboard from an aggregate Checkout Compass report."""
import argparse
import json
import shutil
from pathlib import Path


SOURCES = {
    'demo': {
        'display': 'Fictional demo data',
        'description': 'Generated events for a reproducible demonstration. Counts illustrate the workflow and do not measure a real store.',
    },
    'ga4': {
        'display': 'Google GA4 sample data',
        'description': 'Obfuscated Google Merchandise Store event export. First observed page view defines landing.',
    },
    'ga4-mirror': {
        'display': 'Observed GA4 snapshot',
        'description': 'November 2020 obfuscated Google Merchandise Store events. Session start is the landing proxy. Revenue estimates require transaction IDs and USD amounts, which this export omits.',
    },
    'custom': {
        'display': 'User-provided event data',
        'description': 'Report generated from a user-provided event file. Review source rights before publishing.',
    },
}
