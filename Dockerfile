# comic-import web UI: 7zz (RAR/7z), poppler (PDF) and ComicTagger in the image.
FROM python:3.12-slim

ARG SEVEN_ZIP_URL=https://github.com/ip7z/7zip/releases/download/24.09/7z2409-linux-x64.tar.xz
RUN apt-get update \
 && apt-get install -y --no-install-recommends poppler-utils libicu-dev pkg-config build-essential curl xz-utils \
 && curl -sSfL "$SEVEN_ZIP_URL" | tar -xJ -C /usr/local/bin 7zz \
 && chmod +x /usr/local/bin/7zz \
 && rm -rf /var/lib/apt/lists/*
RUN pip install --no-cache-dir comictagger==1.5.5

WORKDIR /app
COPY pyproject.toml ./
COPY comic_import ./comic_import
RUN pip install --no-cache-dir ".[web]"

# HOME=/data: import journal, Comic Vine cache, covers and GCD dump live in the ./data volume
ENV HOME=/data PORT=8095 PYTHONUNBUFFERED=1
USER 1000:1000
EXPOSE 8095
CMD ["comic-import-web"]
