#!/usr/bin/env python3
"""Reproducible PyTorch training template for tabular classification (CSV).

Shows the practices the ml-model-training skill asks for:
  - fixed seeds, stratified train/val/test split, test set touched exactly once
  - feature normalisation fitted on the training split only (no leakage)
  - majority-class baseline printed next to the model
  - AdamW + LR schedule + gradient clipping + early stopping on validation loss
  - best checkpoint, metrics.json and optional ONNX export for deployment

Usage
  python train_template.py --demo                      # synthetic data smoke test
  python train_template.py --csv data.csv --target label --epochs 100
  python train_template.py --csv data.csv --target label --onnx   # also export model.onnx

Adapt: replace load_csv() / MLP for images (torchvision), audio or text; keep the rest.
"""
from __future__ import annotations

import argparse
import csv
import json
import math
import random
import time
from pathlib import Path

import torch
from torch import nn
from torch.utils.data import DataLoader, TensorDataset


def set_seed(seed: int) -> None:
    random.seed(seed)
    torch.manual_seed(seed)
    if torch.cuda.is_available():
        torch.cuda.manual_seed_all(seed)


# ------------------------------------------------------------------ data
def load_csv(path: Path, target: str) -> tuple[torch.Tensor, torch.Tensor, list[str], list[str]]:
    with path.open(newline="", encoding="utf-8") as f:
        rows = list(csv.DictReader(f))
    if not rows:
        raise ValueError(f"{path} is empty")
    if target not in rows[0]:
        raise ValueError(f"target column '{target}' not in {list(rows[0])}")
    features = [c for c in rows[0] if c != target]
    classes = sorted({r[target] for r in rows})
    cls_idx = {c: i for i, c in enumerate(classes)}
    x = torch.tensor([[float(r[c]) for c in features] for r in rows], dtype=torch.float32)
    y = torch.tensor([cls_idx[r[target]] for r in rows], dtype=torch.long)
    return x, y, features, classes


def make_demo(n: int = 3000, seed: int = 0) -> tuple[torch.Tensor, torch.Tensor, list[str], list[str]]:
    """Three noisy, partly overlapping classes in 8 dimensions."""
    g = torch.Generator().manual_seed(seed)
    centers = torch.randn(3, 8, generator=g) * 2.0
    y = torch.randint(0, 3, (n,), generator=g)
    x = centers[y] + torch.randn(n, 8, generator=g) * 1.5
    return x, y, [f"f{i}" for i in range(8)], ["class_a", "class_b", "class_c"]


def stratified_split(y: torch.Tensor, fractions=(0.7, 0.15, 0.15), seed: int = 0):
    g = torch.Generator().manual_seed(seed)
    parts: list[list[int]] = [[], [], []]
    for c in torch.unique(y).tolist():
        idx = torch.nonzero(y == c).flatten()
        idx = idx[torch.randperm(len(idx), generator=g)].tolist()
        n_train = int(round(fractions[0] * len(idx)))
        n_val = int(round(fractions[1] * len(idx)))
        parts[0] += idx[:n_train]
        parts[1] += idx[n_train:n_train + n_val]
        parts[2] += idx[n_train + n_val:]
    return [torch.tensor(p, dtype=torch.long) for p in parts]


# ------------------------------------------------------------------ model
class MLP(nn.Module):
    def __init__(self, n_in: int, n_out: int, hidden: int = 128, dropout: float = 0.2):
        super().__init__()
        self.net = nn.Sequential(
            nn.Linear(n_in, hidden), nn.ReLU(), nn.Dropout(dropout),
            nn.Linear(hidden, hidden), nn.ReLU(), nn.Dropout(dropout),
            nn.Linear(hidden, n_out),
        )

    def forward(self, x: torch.Tensor) -> torch.Tensor:
        return self.net(x)


class Normalized(nn.Module):
    """Bakes the training-set normalisation into the exported model."""

    def __init__(self, model: nn.Module, mean: torch.Tensor, std: torch.Tensor):
        super().__init__()
        self.model = model
        self.register_buffer("mean", mean)
        self.register_buffer("std", std)

    def forward(self, x: torch.Tensor) -> torch.Tensor:
        return self.model((x - self.mean) / self.std)


# ------------------------------------------------------------------ metrics
@torch.no_grad()
def evaluate(model: nn.Module, loader: DataLoader, n_classes: int, device: torch.device) -> dict:
    model.eval()
    loss_fn = nn.CrossEntropyLoss(reduction="sum")
    total_loss, n = 0.0, 0
    cm = torch.zeros(n_classes, n_classes, dtype=torch.long)
    for xb, yb in loader:
        xb, yb = xb.to(device), yb.to(device)
        logits = model(xb)
        total_loss += loss_fn(logits, yb).item()
        n += len(yb)
        pred = logits.argmax(1)
        for t, p in zip(yb.cpu().tolist(), pred.cpu().tolist()):
            cm[t, p] += 1
    tp = cm.diag().float()
    precision = tp / cm.sum(0).clamp(min=1)
    recall = tp / cm.sum(1).clamp(min=1)
    f1 = 2 * precision * recall / (precision + recall).clamp(min=1e-12)
    return {"loss": total_loss / max(n, 1), "accuracy": tp.sum().item() / max(n, 1),
            "macro_f1": f1.mean().item(), "confusion_matrix": cm.tolist()}


# ------------------------------------------------------------------ main
def main() -> int:
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    src = p.add_mutually_exclusive_group(required=True)
    src.add_argument("--csv", type=Path, help="CSV with numeric feature columns + a target column")
    src.add_argument("--demo", action="store_true", help="use a synthetic dataset")
    p.add_argument("--target", default="label")
    p.add_argument("--epochs", type=int, default=100)
    p.add_argument("--batch-size", type=int, default=64)
    p.add_argument("--lr", type=float, default=1e-3)
    p.add_argument("--weight-decay", type=float, default=1e-4)
    p.add_argument("--hidden", type=int, default=128)
    p.add_argument("--dropout", type=float, default=0.2)
    p.add_argument("--patience", type=int, default=10, help="early-stopping patience in epochs")
    p.add_argument("--seed", type=int, default=42)
    p.add_argument("--out", type=Path, default=Path("runs") / time.strftime("%Y%m%d-%H%M%S"))
    p.add_argument("--onnx", action="store_true", help="export the best model (with normalisation) to ONNX")
    a = p.parse_args()

    set_seed(a.seed)
    device = torch.device("cuda" if torch.cuda.is_available() else "cpu")
    x, y, features, classes = make_demo(seed=a.seed) if a.demo else load_csv(a.csv, a.target)
    train_idx, val_idx, test_idx = stratified_split(y, seed=a.seed)
    print(f"data: {len(y)} rows, {len(features)} features, {len(classes)} classes "
          f"-> train {len(train_idx)} / val {len(val_idx)} / test {len(test_idx)}; device {device}")

    mean = x[train_idx].mean(0)
    std = x[train_idx].std(0).clamp(min=1e-8)         # fitted on train only
    xn = (x - mean) / std

    def loader(idx: torch.Tensor, shuffle: bool) -> DataLoader:
        return DataLoader(TensorDataset(xn[idx], y[idx]), batch_size=a.batch_size, shuffle=shuffle)

    train_dl, val_dl, test_dl = loader(train_idx, True), loader(val_idx, False), loader(test_idx, False)

    majority = torch.bincount(y[train_idx]).argmax().item()
    baseline_acc = (y[test_idx] == majority).float().mean().item()

    model = MLP(len(features), len(classes), a.hidden, a.dropout).to(device)
    opt = torch.optim.AdamW(model.parameters(), lr=a.lr, weight_decay=a.weight_decay)
    sched = torch.optim.lr_scheduler.CosineAnnealingLR(opt, T_max=a.epochs)
    loss_fn = nn.CrossEntropyLoss()

    a.out.mkdir(parents=True, exist_ok=True)
    best_val, best_epoch, bad_epochs, history = math.inf, -1, 0, []
    for epoch in range(1, a.epochs + 1):
        model.train()
        running, seen = 0.0, 0
        for xb, yb in train_dl:
            xb, yb = xb.to(device), yb.to(device)
            opt.zero_grad(set_to_none=True)
            loss = loss_fn(model(xb), yb)
            if not torch.isfinite(loss):
                raise RuntimeError(f"non-finite loss at epoch {epoch}: lower the LR / check inputs for NaN")
            loss.backward()
            nn.utils.clip_grad_norm_(model.parameters(), 1.0)
            opt.step()
            running += loss.item() * len(yb)
            seen += len(yb)
        sched.step()
        val = evaluate(model, val_dl, len(classes), device)
        history.append({"epoch": epoch, "train_loss": running / seen, "val_loss": val["loss"], "val_acc": val["accuracy"]})
        if val["loss"] < best_val - 1e-4:
            best_val, best_epoch, bad_epochs = val["loss"], epoch, 0
            torch.save({"model": model.state_dict(), "mean": mean, "std": std, "features": features,
                        "classes": classes, "args": {k: str(v) for k, v in vars(a).items()}}, a.out / "best.pt")
        else:
            bad_epochs += 1
        if epoch == 1 or epoch % 10 == 0 or bad_epochs == 0:
            print(f"epoch {epoch:3d}  train_loss {running / seen:.4f}  val_loss {val['loss']:.4f}  val_acc {val['accuracy']:.3f}")
        if bad_epochs >= a.patience:
            print(f"early stop at epoch {epoch} (best epoch {best_epoch})")
            break

    ckpt = torch.load(a.out / "best.pt", map_location=device)
    model.load_state_dict(ckpt["model"])
    test = evaluate(model, test_dl, len(classes), device)    # the only time the test split is used
    print(f"TEST  acc {test['accuracy']:.3f}  macro-F1 {test['macro_f1']:.3f}  "
          f"(majority-class baseline acc {baseline_acc:.3f}); best epoch {best_epoch}")
    print("confusion matrix (rows = true, cols = predicted):", test["confusion_matrix"])

    metrics = {"test": test, "baseline_accuracy": baseline_acc, "best_epoch": best_epoch,
               "classes": classes, "history": history}
    (a.out / "metrics.json").write_text(json.dumps(metrics, indent=2))

    if a.onnx:
        export = Normalized(model.cpu().eval(), mean, std)
        dummy = torch.zeros(1, len(features))
        path = a.out / "model.onnx"
        try:
            try:
                torch.onnx.export(export, (dummy,), str(path), input_names=["features"], output_names=["logits"],
                                  dynamic_axes={"features": {0: "batch"}, "logits": {0: "batch"}}, dynamo=False)
            except TypeError:  # older torch without the dynamo argument
                torch.onnx.export(export, (dummy,), str(path), input_names=["features"], output_names=["logits"],
                                  dynamic_axes={"features": {0: "batch"}, "logits": {0: "batch"}})
            print(f"ONNX model (normalisation included): {path}")
        except Exception as e:  # missing onnx package etc.
            print(f"ONNX export skipped: {e} -- try 'pip install onnx onnxscript'")

    print(f"artifacts in {a.out}/ (best.pt, metrics.json)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
