FROM python:3.11-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    DUIREAD_DB=/data/duidui.db

WORKDIR /app

COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY app ./app
COPY seed.py ./seed.py

RUN mkdir -p /data
VOLUME ["/data"]

EXPOSE 5000

# 启动前灌入演示数据（卷已存在时幂等跳过），再由 gunicorn 提供服务
CMD ["sh", "-c", "python -I seed.py && gunicorn --bind 0.0.0.0:5000 --workers 2 --timeout 120 app.wsgi:app"]
