FROM python:3.12-slim

WORKDIR /app

# System deps for pandas/pdfplumber wheels + fonts
RUN apt-get update && apt-get install -y --no-install-recommends \
        fonts-dejavu-core \
    && rm -rf /var/lib/apt/lists/*

COPY app/backend/requirements.txt ./requirements.txt
RUN pip install --no-cache-dir -r requirements.txt

COPY app/backend/ ./app/backend/
COPY app/frontend/dist/ ./app/frontend/dist/

WORKDIR /app/app/backend

EXPOSE 8000

CMD ["uvicorn", "main:app", "--host", "0.0.0.0", "--port", "8000"]