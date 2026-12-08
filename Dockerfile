FROM python:3.11-slim
ENV PYTHONUNBUFFERED=1 NONPROFIT_DATA_DIR=/app/data
WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY . .
RUN mkdir -p /app/data /app/uploads
EXPOSE 8501
CMD ["sh", "-c", "streamlit run app_v2.py --server.port=${PORT:-8501} --server.address=0.0.0.0 --server.headless=true"]
