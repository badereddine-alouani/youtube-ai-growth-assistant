import pytest

# This file holds all shared fixtures for both /app and /ingestion tests.
# Any fixture defined here is automatically available to all test files.

@pytest.fixture
def sample_youtube_analytics_response():
    """
    Example fixture: A mock response from the YouTube Analytics API.
    Use this to test your parsing logic in test_ingest.py without hitting the network
    or using your API quota.
    """
    return {
        "columnHeaders": [
            {"name": "video", "dataType": "STRING"},
            {"name": "views", "dataType": "INTEGER"},
            {"name": "averageViewDuration", "dataType": "INTEGER"}
        ],
        "rows": [
            ["abc123xyz", 1500, 240],
            ["def456uvw", 800, 120]
        ]
    }
