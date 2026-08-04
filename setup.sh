#!/bin/bash
# HF Spaces setup script - runs before Streamlit app starts
# Installs Playwright Chromium browser

echo "=== Setup: Installing Playwright Chromium ==="
python -m playwright install chromium --with-deps 2>&1 || {
    echo "=== Setup: playwright install failed, trying without --with-deps ==="
    python -m playwright install chromium 2>&1
}
echo "=== Setup: Playwright Chromium installed ==="
echo "=== Setup: Browsers list ==="
python -m playwright install --dry-run 2>&1 || true
