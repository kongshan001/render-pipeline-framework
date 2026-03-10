#!/bin/bash

# Build and install script for Render Pipeline Framework

set -e

echo "==================================="
echo "Building Render Pipeline Framework"
echo "==================================="

# Check Python version
if ! command -v python3 &> /dev/null; then
    echo "Error: Python 3 is required"
    exit 1
fi

PYTHON_VERSION=$(python3 --version | cut -d' ' -f2 | cut -d'.' -f1,2)
echo "Python version: $PYTHON_VERSION"

# Install dependencies
echo ""
echo "Installing dependencies..."
pip install -e .[dev]

# Run tests
echo ""
echo "==================================="
echo "Running tests"
echo "==================================="
pytest -v

# Build documentation (optional)
echo ""
echo "==================================="
echo "Installation complete!"
echo "==================================="
echo ""
echo "Quick start:"
echo "  python -c \"from render_pipeline import Pipeline; print('✓ Import successful')\""
echo ""
echo "View examples:"
echo "  ls examples/"
echo ""
echo "Run full example:"
echo "  python examples/bloom_example.py"
