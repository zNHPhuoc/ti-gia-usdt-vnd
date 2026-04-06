FROM python:3.10-slim
# FROM python:alpine3.19

WORKDIR /app

COPY . /app

RUN pip install --no-cache-dir -r requirement.txt

RUN apt-get update && apt-get install -y iputils-ping && rm -rf /var/lib/apt/lists/*

CMD ["python", "main.py"]