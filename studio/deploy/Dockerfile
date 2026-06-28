FROM python:3.12-slim

WORKDIR /app

RUN apt-get update && apt-get install -y --no-install-recommends curl ca-certificates \
    && rm -rf /var/lib/apt/lists/*

COPY . /app/

RUN pip install --no-cache-dir pillow

ENV STUDIO_HOST=0.0.0.0
ENV STUDIO_PORT=8765
ENV STUDIO_PUBLIC_URL=https://studio.notifao.com
ENV STUDIO_HOSTNAME=studio.notifao.com
ENV STUDIO_REQUIRE_APPROVAL=1

EXPOSE 8765

VOLUME ["/app/studio/templates", "/app/sites", "/app/studio/site-dna"]

CMD ["python3", "studio/server.py", "--port", "8765"]
