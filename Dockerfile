FROM python:3.12-slim

ENV PYTHONUNBUFFERED=1 \
    PYTHONDONTWRITEBYTECODE=1

RUN useradd -m -u 1000 user

USER user

ENV HOME=/home/user \
    PATH=/home/user/.local/bin:$PATH

WORKDIR $HOME/app

COPY --chown=user requirements-deploy.txt .

RUN pip install --no-cache-dir --user -r requirements-deploy.txt

COPY --chown=user src ./src
COPY --chown=user models/deployment ./models/deployment

EXPOSE 10000

# FastAPI runs internally; Streamlit listens on Render's assigned port.
CMD ["sh", "-c", "python -m uvicorn src.api.main:app --host 127.0.0.1 --port 8000 & exec python -m streamlit run src/app/app.py --server.port ${PORT:-10000} --server.address 0.0.0.0 --server.headless true"]