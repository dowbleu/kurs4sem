FROM python:3.12-slim

WORKDIR /app

RUN apt-get update && \
    apt-get install -y gcc || (sleep 5 && apt-get update && apt-get install -y gcc) && \
    rm -rf /var/lib/apt/lists/*

# Копирование requirements
COPY requirements.txt .

# Установка Python зависимостей
RUN pip install --no-cache-dir -r requirements.txt

# Копирование проекта
COPY . .

RUN mkdir -p /app/staticfiles /app/media && chmod +x deploy/entrypoint.sh

ENTRYPOINT ["/app/deploy/entrypoint.sh"]
CMD ["python", "manage.py", "runserver", "0.0.0.0:8000"]

