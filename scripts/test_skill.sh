#!/bin/bash
# Test script for AI CV Generator Skill
# Verifies all dependencies and runs a quick validation

set -e  # Exit on error

echo "=================================="
echo "AI CV Generator - Skill Test"
echo "=================================="
echo ""

# Check Python version
echo "✓ Checking Python version..."
PYTHON_VERSION=$(python3 --version 2>&1 | awk '{print $2}')
echo "  Python version: $PYTHON_VERSION"
echo ""

# Check if requirements are installed
echo "✓ Checking dependencies..."
python3 -c "import pydantic; print('  pydantic: OK')"
python3 -c "import jinja2; print('  jinja2: OK')"
python3 -c "import httpx; print('  httpx: OK')"
python3 -c "import docx; print('  python-docx: OK')"

# WeasyPrint check (may fail on some systems)
if python3 -c "import weasyprint" 2>/dev/null; then
    echo "  weasyprint: OK"
else
    echo "  weasyprint: ⚠️  NOT INSTALLED (PDF generation will fail)"
    echo "     Install system dependencies first (see README_SKILL.md)"
fi
echo ""

# Check API keys
echo "✓ Checking API keys..."
if [ -n "$OPENAI_API_KEY" ]; then
    echo "  OPENAI_API_KEY: ✓ SET"
elif [ -n "$GEMINI_API_KEY" ]; then
    echo "  GEMINI_API_KEY: ✓ SET"
else
    echo "  ⚠️  WARNING: No API keys found!"
    echo "     Set OPENAI_API_KEY or GEMINI_API_KEY to use AI generation"
    echo "     You can still test render-only mode"
fi
echo ""

# Check if example file exists
echo "✓ Checking example files..."
if [ -f "example_input.json" ]; then
    echo "  example_input.json: ✓ EXISTS"
else
    echo "  ⚠️  example_input.json not found (expected in project root)"
fi
echo ""

# Validate JSON structure
echo "✓ Validating example input JSON..."
python3 -c "
import json
with open('example_input.json', 'r') as f:
    data = json.load(f)
    required = ['name', 'email', 'phone', 'location', 'target_position']
    missing = [k for k in required if k not in data]
    if missing:
        print(f'  ⚠️  Missing required fields: {missing}')
    else:
        print('  ✓ All required fields present')
        print(f'  Candidate: {data[\"name\"]}')
        print(f'  Target: {data[\"target_position\"]}')
"
echo ""

# Test script syntax
echo "✓ Checking generate_cv.py syntax..."
python3 -m py_compile scripts/generate_cv.py
echo "  ✓ Script syntax valid"
echo ""

echo "=================================="
echo "✓ All checks passed!"
echo "=================================="
echo ""
echo "Ready to generate CVs!"
echo ""
echo "Quick start:"
echo "  1. Set API key: export OPENAI_API_KEY='sk-...'"
echo "  2. Run: python scripts/generate_cv.py --input example_input.json"
echo ""
echo "For full documentation, see SKILL.md"
