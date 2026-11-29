FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1
WORKDIR /srv
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY zoj_main ./zoj_main

USER 65534:65534
EXPOSE 8081
CMD ["uvicorn", "zoj_main.app:app", "--host", "0.0.0.0", "--port", "8081", "--lifespan", "off", "--no-proxy-headers"]
