FROM python:3.11-slim

WORKDIR /site
COPY demo-web/index.html ./index.html

EXPOSE 80

CMD ["python", "-m", "http.server", "80"]
