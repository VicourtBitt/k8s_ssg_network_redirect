FROM mirror.gcr.io/library/python:3.12-slim
WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY ssg ./ssg
ENV PYTHONUNBUFFERED=1 SSG_OUTPUT_DIR=/site
CMD ["python", "-m", "ssg.generate"]
