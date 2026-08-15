"""Train the GRU score predictor on the (webpage, report) pairs collected in
GRU/webpages/ and GRU/testresults/ (saved automatically by the backend every
time a page is tested).

Usage:
    python train.py
    python train.py --epochs 50 --batch-size 8 --lr 0.001

Requires: pip install -r requirements.txt
"""

import argparse
import json
import random
from pathlib import Path

import torch
import torch.nn as nn
from torch.utils.data import DataLoader, random_split

from dataset import Vocab, WebpageScoreDataset, collate_batch, load_pairs
from model import GRUScorePredictor

MODEL_DIR = Path(__file__).resolve().parent / "model"
MIN_SAMPLES = 4   # below this, a train/val split is meaningless


def set_seed(seed: int = 42) -> None:
    random.seed(seed)
    torch.manual_seed(seed)


def train(args: argparse.Namespace) -> None:
    set_seed()

    pairs = load_pairs()
    if len(pairs) < MIN_SAMPLES:
        raise SystemExit(
            f"Only found {len(pairs)} sample(s) in GRU/webpages + GRU/testresults. "
            f"Need at least {MIN_SAMPLES}. Test a few more pages first — every "
            "call to /api/ai/generate saves one training sample automatically."
        )

    vocab = Vocab.build([tokens for tokens, _ in pairs])
    dataset = WebpageScoreDataset(pairs, vocab)

    val_size = max(1, int(len(dataset) * args.val_split))
    train_size = len(dataset) - val_size
    train_ds, val_ds = random_split(dataset, [train_size, val_size])

    train_loader = DataLoader(
        train_ds, batch_size=args.batch_size, shuffle=True, collate_fn=collate_batch
    )
    val_loader = DataLoader(
        val_ds, batch_size=args.batch_size, shuffle=False, collate_fn=collate_batch
    )

    device = torch.device("cuda" if torch.cuda.is_available() else "cpu")
    model = GRUScorePredictor(vocab_size=len(vocab)).to(device)
    optimizer = torch.optim.Adam(model.parameters(), lr=args.lr)
    loss_fn = nn.MSELoss()

    print(f"Training on {train_size} samples, validating on {val_size} | "
          f"vocab size {len(vocab)} | device {device}")

    best_val_loss = float("inf")
    MODEL_DIR.mkdir(parents=True, exist_ok=True)

    for epoch in range(1, args.epochs + 1):
        model.train()
        train_loss = 0.0
        for token_ids, lengths, scores in train_loader:
            token_ids, lengths, scores = token_ids.to(device), lengths, scores.to(device)

            optimizer.zero_grad()
            preds = model(token_ids, lengths)
            loss = loss_fn(preds, scores)
            loss.backward()
            optimizer.step()

            train_loss += loss.item() * len(scores)
        train_loss /= train_size

        model.eval()
        val_loss = 0.0
        with torch.no_grad():
            for token_ids, lengths, scores in val_loader:
                token_ids, scores = token_ids.to(device), scores.to(device)
                preds = model(token_ids, lengths)
                val_loss += loss_fn(preds, scores).item() * len(scores)
        val_loss /= val_size

        print(f"epoch {epoch:3d}/{args.epochs} | train MSE {train_loss:8.2f} "
              f"(RMSE {train_loss ** 0.5:6.2f}) | val MSE {val_loss:8.2f} "
              f"(RMSE {val_loss ** 0.5:6.2f})")

        if val_loss < best_val_loss:
            best_val_loss = val_loss
            torch.save(model.state_dict(), MODEL_DIR / "gru_score_model.pt")
            (MODEL_DIR / "vocab.json").write_text(
                json.dumps(vocab.to_json()), encoding="utf-8"
            )

    print(f"\nBest val RMSE: {best_val_loss ** 0.5:.2f} points (on a 0-100 score)")
    print(f"Saved model -> {MODEL_DIR / 'gru_score_model.pt'}")
    print(f"Saved vocab -> {MODEL_DIR / 'vocab.json'}")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--epochs", type=int, default=30)
    parser.add_argument("--batch-size", type=int, default=4)
    parser.add_argument("--lr", type=float, default=1e-3)
    parser.add_argument("--val-split", type=float, default=0.2)
    train(parser.parse_args())
