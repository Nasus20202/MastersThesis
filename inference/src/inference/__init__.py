"""Rents the GPU that serves the benchmark's models, for a benchmark anywhere to
use as LLAMA_BASE_URL and EMBEDDING_BASE_URL: Vast.ai (inference.vast) or
Modal (inference.modal). Both run inference/serve.sh in the pinned llama.cpp image.
Kaggle is the third provider; its KIS configuration is in inference/kis/."""
