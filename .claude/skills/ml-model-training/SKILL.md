---
name: ml-model-training
description: Training, fine-tuning, evaluating and deploying machine-learning models — deciding whether training is needed at all, dataset collection and labelling, train/val/test splits without leakage, baselines, PyTorch training loops, transfer learning, LLM fine-tuning (LoRA / QLoRA), metrics and error analysis, fixing over/underfitting, hyperparameter search, experiment tracking, and export / quantization (ONNX, TensorRT, TFLite, int8) for servers, browsers or microcontrollers. Use for "huấn luyện AI", "train model", "fine-tune", "học máy", "deep learning", "PyTorch", "dataset", "mô hình AI", "nhận dạng ảnh", "phân loại".
---

# Training and deploying ML models

## 0. Decide whether to train at all

| Situation | Usually best |
|---|---|
| Text tasks (Q&A over documents, classification, extraction, chat) for a website | Prompting a hosted LLM + retrieval (RAG) — see `ai-web-integration`; fine-tune only if evaluation shows prompting cannot reach the target |
| Images / audio / sensor data with a standard task | Transfer learning from a pretrained backbone (ResNet/EfficientNet/ViT, YOLO, wav2vec/Whisper features) |
| Small tabular data | Gradient-boosted trees (XGBoost / LightGBM / CatBoost) first; neural nets only if they beat it |
| Must run on an MCU / offline | Small CNN / 1D-CNN / tiny MLP, quantized to int8 (see section 6) |

Write the success criterion before starting: metric, threshold, latency/memory budget, and what the current non-ML baseline achieves.

## 1. Data

- Collect data that matches deployment conditions (same sensor, lighting, microphone, users). A model is only as good as the match between training and real data.
- Label guidelines written down; measure label agreement on a sample; fix ambiguous classes before training.
- **Splits**: train / validation / test (e.g. 70/15/15, stratified). Split by *group* when samples are correlated (same patient, same device, same recording session, same product) and by *time* for forecasting — random splits there leak information and inflate scores.
- Fit normalisation, tokenizers, feature selection and augmentation statistics on **train only**.
- The test set is used **once**, at the end. Tune on validation (or cross-validation).
- Inspect class balance; for imbalance use class weights / focal loss / resampling and report per-class metrics, not just accuracy.
- Version datasets (DVC, Hugging Face datasets, or at least a hash + manifest).

## 2. Baseline first

Majority class / mean predictor → simple model (logistic regression, trees) → pretrained model with a new head → full fine-tune. Each step must beat the previous one on validation, otherwise stop and look at the data.

## 3. Training — `scripts/train_template.py`

A runnable, reproducible template (seeds, stratified split, train-only normalisation, AdamW + cosine schedule, gradient clipping, early stopping, best checkpoint, metrics.json, optional ONNX export with normalisation baked in):

```bash
python scripts/train_template.py --demo                        # smoke test on synthetic data
python scripts/train_template.py --csv data.csv --target label --onnx
```

Start sanity checks before long runs:
1. Overfit a single small batch (loss → ~0). If it cannot, there is a bug.
2. Check the loss at step 0 (≈ ln(#classes) for balanced cross-entropy).
3. Visualise a few inputs *after* preprocessing and augmentation, with their labels.
4. Learning-rate range test or a short sweep (1e-4 … 1e-2 for AdamW from scratch, 1e-5 … 1e-4 when fine-tuning pretrained weights).

## 4. Diagnosing training

| Observation | Action |
|---|---|
| Train loss not decreasing | LR too high/low, bug in labels/preprocessing, frozen layers, wrong loss for the output |
| Loss becomes NaN | Lower LR, gradient clipping, check inputs for NaN/inf, use bf16 instead of fp16 |
| Train good, validation bad (overfitting) | More / more varied data, augmentation, weight decay, dropout, smaller model, early stopping |
| Both train and validation poor (underfitting) | Bigger model, train longer, better features, lower regularisation |
| Validation good, real-world bad | Distribution shift or leakage — compare deployment data with training data, re-split by group/time |
| Accuracy high but useless | Class imbalance — look at per-class recall, confusion matrix, PR curves |

Always do **error analysis**: look at the worst misclassified samples, group them by cause, fix the biggest group (often data or labels), retrain.

## 5. Fine-tuning large models

- Images/audio: freeze the backbone, train the head; then unfreeze the top blocks with a 10× lower LR.
- LLMs: LoRA / QLoRA (PEFT, TRL) on a few hundred to a few thousand high-quality examples in the target format; evaluate against the prompted base model on the same held-out set. Keep a held-out set of real user questions.
- Track experiments (TensorBoard, MLflow, Weights & Biases, Trackio): config, data version, git commit, metrics, artifacts.
- The Hugging Face plugin ("huggingface-skills" in the plugin directory) adds Hub-specific training/deployment skills.

## 6. Export and deployment

| Target | Path |
|---|---|
| Server (CPU/GPU) | TorchScript / ONNX Runtime / TensorRT; batch requests; measure p95 latency |
| Browser | ONNX Runtime Web or Transformers.js (WebGPU/WASM); keep models small, quantize |
| Mobile | Core ML, TFLite / LiteRT, ExecuTorch |
| Microcontroller | int8 post-training quantization (or quantization-aware training) → TFLite Micro / ESP-DL / STM32Cube.AI / Edge Impulse; check flash, RAM (tensor arena) and inference time on the device (see `embedded-firmware`) |

After every conversion, compare outputs of the exported model with the original on the same test vectors (max absolute difference, accuracy drop) — conversion and quantization bugs are silent.

Monitor in production: input distribution drift, confidence distribution, a sample of predictions reviewed by humans, and a path to add mislabelled cases back to the training set.

Related skills: `ai-web-integration` (put models/LLMs on a website), `embedded-firmware` (edge AI).
