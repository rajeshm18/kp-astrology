# Public guest version - see DEPLOY.md. Needs KP_PUBLIC_HOST and KP_LLM_KEY at run time.
FROM python:3.12-slim
WORKDIR /app
COPY requirements.txt .
# pysweph is compiled from source
RUN apt-get update && apt-get install -y --no-install-recommends build-essential \
 && pip install --no-cache-dir -r requirements.txt \
 && apt-get purge -y build-essential && apt-get autoremove -y && rm -rf /var/lib/apt/lists/*
COPY . .
RUN python -m app.build_places && useradd --create-home kp
USER kp
ENV PORT=8080
EXPOSE 8080
CMD ["python", "-m", "app"]
