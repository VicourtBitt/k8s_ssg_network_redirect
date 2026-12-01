FROM mirror.gcr.io/library/python:3.12-slim
WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY cms ./cms
COPY data ./data
ENV PYTHONUNBUFFERED=1
EXPOSE 8000
# Single worker so the in-memory fault switch (/admin/fault) is consistent.
CMD ["gunicorn", "--bind", "0.0.0.0:8000", "--workers", "1", "--threads", "8", "cms.wsgi:app"]
