FROM python:3.12-slim
ENV PYTHONUNBUFFERED=1 PYTHONDONTWRITEBYTECODE=1
WORKDIR /srv
RUN apt-get update && apt-get install -y --no-install-recommends tesseract-ocr tesseract-ocr-eng libgomp1 ca-certificates && rm -rf /var/lib/apt/lists/* && useradd -m -u 10001 resolve
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY backend backend
COPY setup_model.py setup_nli.py ./
RUN python setup_model.py && python setup_nli.py
COPY app.py index.html benchmark.py benchmark_cases.json ./
COPY tests tests
COPY samples samples
USER resolve
EXPOSE 8000
CMD ["python","-m","uvicorn","app:app","--host","0.0.0.0","--port","8000","--no-access-log","--no-proxy-headers"]
