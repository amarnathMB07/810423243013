FROM python:3.13-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1

WORKDIR /app

RUN apt-get update \
    && apt-get install -y --no-install-recommends default-jre-headless libreoffice \
    && rm -rf /var/lib/apt/lists/*

COPY requirements-deploy.txt .
RUN pip install --no-cache-dir -r requirements-deploy.txt

COPY project_reviewer ./project_reviewer
COPY frontend ./frontend
COPY streamlit_app.py .

EXPOSE 8000 8501

CMD ["python", "-m", "uvicorn", "project_reviewer.api:app", "--host", "0.0.0.0", "--port", "8000"]
