#!/bin/bash

# Quick test script

set -e

echo "Running render pipeline framework tests..."

# Install dev dependencies if not present
pip install pytest pytest-asyncio coverage -q

# Run tests
pytest -v --tb=short

# Run example
echo ""
echo "Running bloom example..."
python examples/bloom_example.py

echo ""
echo "All tests passed! ✓"
