FROM mirror.gcr.io/library/python:3.12-slim
WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY failover ./failover
ENV PYTHONUNBUFFERED=1
USER 65534
CMD ["python", "-m", "failover.main"]
