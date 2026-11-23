FROM python:3.12-slim
WORKDIR /app
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt && \
    pip install --no-cache-dir --no-deps underthesea==6.8.4 && \
    pip install --no-cache-dir python-crfsuite nltk && \
    pip install --no-cache-dir "onnxruntime>=1.19,<2.0"

RUN apt-get update && apt-get install -y --no-install-recommends \
    libgl1 \
    libglib2.0-0 \
    && rm -rf /var/lib/apt/lists/*

RUN pip install --no-cache-dir "gradio-client>=1.5,<2.0" "underthesea_core"

# Runtime only: existing AI 3.4 inference code/assets and the already-trained
# AI 3.5 Random Forest artifacts. No training data or training command is copied.
COPY app ./app
COPY test_fashionnet.py ./test_fashionnet.py
COPY experiments ./experiments
COPY training/body_shape_baseline ./training/body_shape_baseline
COPY training/bodym_ratio_baseline_v1 ./training/bodym_ratio_baseline_v1
COPY training/recommendation_scorer_v1/feature_pipeline.py ./training/recommendation_scorer_v1/feature_pipeline.py
COPY models/fashionnet.pt ./models/fashionnet.pt
COPY models/recommendation_scorer_v1 ./models/recommendation_scorer_v1
COPY models/recommendation_scorer_v3 ./models/recommendation_scorer_v3
COPY models/body_shape_baseline ./models/body_shape_baseline
COPY models/body_shape_ensemble_v3 ./models/body_shape_ensemble_v3
COPY models/bodym_ratio_baseline ./models/bodym_ratio_baseline
COPY weights ./weights
RUN mkdir -p uploads
ENV PYTHONPATH=/app:/app/training/recommendation_scorer_v1
EXPOSE 8000
CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000"]
