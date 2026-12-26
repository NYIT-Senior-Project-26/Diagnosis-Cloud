FROM python:3.13-slim
RUN apt-get update && apt-get install -y --no-install-recommends libgomp1 && rm -rf /var/lib/apt/lists/*

# LightGBM starts one thread per CPU it can see. On Render that's every core of the host,
# not the container's share, which oversubscribes the CPU. One thread is the fastest there.
ENV OMP_NUM_THREADS=1 \
    PYTHONUNBUFFERED=1

WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY . .
# Train only the model the server uses. `python -m ml_layer.train_model` also runs a 5-fold
# accuracy check first, which takes ~9 minutes on Render's build machine; run it locally instead.
RUN python -c "from ml_layer.train_model import train_and_save; train_and_save(); print('Saved model')"
CMD ["sh", "-c", "uvicorn app.main:app --host 0.0.0.0 --port ${PORT:-8000}"]
