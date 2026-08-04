# ── Base image: Playwright official (Chromium pre-installed) ──
# This image includes Python 3.11 + all browser system dependencies
FROM mcr.microsoft.com/playwright/python:v1.49.0-noble

WORKDIR /app

# ── Install Python dependencies ──
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

# ── Copy application code ──
COPY crawler/ ./crawler/
COPY crawler_runner.py .
COPY app.py .
COPY batch_crawl.py .
COPY keywords.txt .

# ── Create runtime directories ──
RUN mkdir -p results

# ── Environment ──
ENV PYTHONUNBUFFERED=1
ENV PYTHONIOENCODING=utf-8
ENV CRAWLER_PASSWORD=amazon86
ENV HOME=/app
# RENDER env var activates low-memory Chromium flags
ENV RENDER=1
# Default port (Render overrides with PORT=10000)
ENV PORT=7860

# ── Expose port ──
EXPOSE ${PORT}

# ── Health check (uses PORT env var) ──
HEALTHCHECK --interval=30s --timeout=10s --retries=3 \
    CMD curl -f http://localhost:${PORT}/_stcore/health || exit 1

# ── Run Streamlit (shell form for $PORT expansion) ──
CMD streamlit run app.py \
     --server.port=${PORT} \
     --server.address=0.0.0.0 \
     --server.headless=true \
     --server.maxUploadSize=50 \
     --browser.gatherUsageStats=false
