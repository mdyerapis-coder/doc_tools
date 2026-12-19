FROM python:3.12-slim-bookworm

WORKDIR /app

# System deps for pandas/pdfplumber wheels + fonts + server-side OCR
RUN apt-get update && apt-get install -y --no-install-recommends \
        fonts-dejavu-core \
        tesseract-ocr \
        tesseract-ocr-eng \
        poppler-utils \
    && rm -rf /var/lib/apt/lists/*
ENV TESSDATA_PREFIX=/usr/share/tesseract-ocr/5/tessdata

COPY app/backend/requirements.txt ./requirements.txt
RUN pip install --no-cache-dir -r requirements.txt

COPY app/backend/ ./app/backend/
COPY app/frontend/dist/ ./app/frontend/dist/
COPY scripts/ ./scripts/
COPY assets/ ./assets/

RUN useradd --create-home --uid 10001 app && chown -R app:app /app
USER app

WORKDIR /app/app/backend

EXPOSE 8000

HEALTHCHECK --interval=30s --timeout=6s --start-period=15s --retries=3 \
  CMD python3 -c "import os,base64,urllib.request; u=os.environ.get('DOC_TOOLS_USER','admin'); p=os.environ.get('DOC_TOOLS_PASSWORD','change-me'); h={'Authorization':'Basic '+base64.b64encode((u+':'+p).encode()).decode()}; urllib.request.urlopen(urllib.request.Request('http://127.0.0.1:8000/api/health',headers=h),timeout=5)"

CMD ["uvicorn", "main:app", "--host", "0.0.0.0", "--port", "8000"]