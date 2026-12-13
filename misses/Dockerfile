FROM python:3.12-slim-bookworm
ENV PYTHONUNBUFFERED=1 PYTHONDONTWRITEBYTECODE=1
WORKDIR /srv
RUN apt-get update && apt-get install --no-install-recommends -y libjpeg-turbo-progs && rm -rf /var/lib/apt/lists/*
COPY requirements.txt .
RUN pip install --no-cache-dir --disable-pip-version-check -r requirements.txt
COPY app.py images.py policy.py store.py ./
COPY templates ./templates
COPY static ./static
USER 65532:65532
EXPOSE 8080
CMD ["gunicorn","--bind","0.0.0.0:8080","--worker-tmp-dir","/dev/shm","--workers","1","--threads","4","--timeout","75","app:google_app()"]
