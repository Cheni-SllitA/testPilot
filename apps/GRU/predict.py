"""Load the trained GRU model and predict a score for a new webpage's HTML.

Usage:
    python predict.py path/to/page.html
"""

import argparse
import json
from pathlib import Path

import torch

from dataset import Vocab, tokenize_html
from model import GRUScorePredictor

MODEL_DIR = Path(__file__).resolve().parent / "model"


def load_model() -> tuple[GRUScorePredictor, Vocab]:
    vocab_path = MODEL_DIR / "vocab.json"
    weights_path = MODEL_DIR / "gru_score_model.pt"
    if not vocab_path.exists() or not weights_path.exists():
        raise SystemExit("No trained model found. Run `python train.py` first.")

    vocab = Vocab.from_json(json.loads(vocab_path.read_text(encoding="utf-8")))
    model = GRUScorePredictor(vocab_size=len(vocab))
    model.load_state_dict(torch.load(weights_path, map_location="cpu"))
    model.eval()
    return model, vocab


def predict_score(html: str, model: GRUScorePredictor, vocab: Vocab) -> float:
    tokens = tokenize_html(html)
    if not tokens:
        return 0.0
    ids = torch.tensor([vocab.encode(tokens)], dtype=torch.long)
    lengths = torch.tensor([len(tokens)], dtype=torch.long)
    with torch.no_grad():
        pred = model(ids, lengths).item()
    return max(0.0, min(100.0, pred))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("html_file", help="Path to an .html file to score")
    args = parser.parse_args()

    html = Path(args.html_file).read_text(encoding="utf-8")
    model, vocab = load_model()
    score = predict_score(html, model, vocab)
    print(f"Predicted score: {score:.1f} / 100")
