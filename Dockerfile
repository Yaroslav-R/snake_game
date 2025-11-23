FROM python:3.12-slim

RUN apt-get update && apt-get install -y g++ && rm -rf /var/lib/apt/lists/*

WORKDIR /app

COPY . /app

# Просто копируем как есть и даем права
RUN chmod +x bots/* 2>/dev/null || true

# Компилируем ботов в /app/bin чтобы не переписывать /app/bots при bind mount
RUN mkdir -p /app/bin && \
    g++ -O2 -static -std=c++17 bots/wall_bot.cpp -o /app/bots/wall_bot && \
    g++ -O2 -static -std=c++17 bots/random_bot.cpp -o /app/bots/random_bot && \
    chmod +x /app/bots/wall_bot /app/bots/random_bot

RUN pip install --no-cache-dir -r requirements.txt

CMD ["python", "bot.py"]