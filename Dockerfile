FROM python:3.12-slim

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

WORKDIR /app/app/backend

EXPOSE 8000

CMD ["uvicorn", "main:app", "--host", "0.0.0.0", "--port", "8000"]