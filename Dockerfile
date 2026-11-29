FROM python:3.11-slim
ENV PYTHONUNBUFFERED=1 MPLBACKEND=Agg PIP_NO_CACHE_DIR=1 MPLCONFIGDIR=/tmp/mpl
WORKDIR /app
COPY requirements.txt requirements-server.txt ./
RUN pip install -r requirements-server.txt
COPY carsensors ./carsensors
COPY server ./server
RUN useradd --create-home app
USER app
# The platform sets PORT (8000 locally). ONE worker: analyses are serialized to stay inside 512 MB.
CMD ["sh", "-c", "uvicorn server.app:app --host 0.0.0.0 --port ${PORT:-8000} --workers 1"]
