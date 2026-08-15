"""Build a vocabulary and a PyTorch Dataset from the (webpage, report) pairs
saved by the backend into GRU/webpages/<id>.html and GRU/testresults/<id>.json.

Each pair becomes one training example:
    input  = tokens extracted from the page's HTML
    target = the report's score (0-100), the label the GRU learns to predict
"""

import json
import re
from collections import Counter
from pathlib import Path

import torch
from torch.utils.data import Dataset

WEBPAGES_DIR = Path(__file__).resolve().parent / "webpages"
RESULTS_DIR = Path(__file__).resolve().parent / "testresults"

PAD_TOKEN, UNK_TOKEN = "<pad>", "<unk>"
MAX_TOKENS = 800          # cap sequence length so training stays fast
MAX_VOCAB_SIZE = 6000
MIN_TOKEN_FREQ = 2        # tokens seen fewer times than this become <unk>

# Strip elements that carry no signal for scoring, then split what's left into
# tag names, attribute names, and words — losing exact markup but keeping the
# vocabulary the GRU actually needs to learn from (structure + content words).
_STRIP_RE = re.compile(r"<(script|style|svg)\b[^>]*>.*?</\1>", re.DOTALL | re.IGNORECASE)
_COMMENT_RE = re.compile(r"<!--.*?-->", re.DOTALL)
_TOKEN_RE = re.compile(r"[a-zA-Z][a-zA-Z0-9\-]*")


def tokenize_html(html: str) -> list[str]:
    if not html:
        return []
    html = _STRIP_RE.sub(" ", html)
    html = _COMMENT_RE.sub(" ", html)
    tokens = _TOKEN_RE.findall(html.lower())
    return tokens[:MAX_TOKENS]


def load_pairs() -> list[tuple[list[str], float]]:
    """Match webpages/<id>.html with testresults/<id>.json by filename stem."""
    pairs = []
    for html_file in sorted(WEBPAGES_DIR.glob("*.html")):
        report_file = RESULTS_DIR / f"{html_file.stem}.json"
        if not report_file.exists():
            continue
        report = json.loads(report_file.read_text(encoding="utf-8"))
        score = report.get("score")
        if score is None:
            continue
        tokens = tokenize_html(html_file.read_text(encoding="utf-8"))
        if not tokens:
            continue
        pairs.append((tokens, float(score)))
    return pairs


class Vocab:
    def __init__(self, token_to_idx: dict[str, int]):
        self.token_to_idx = token_to_idx
        self.idx_to_token = {i: t for t, i in token_to_idx.items()}

    def __len__(self) -> int:
        return len(self.token_to_idx)

    def encode(self, tokens: list[str]) -> list[int]:
        unk = self.token_to_idx[UNK_TOKEN]
        return [self.token_to_idx.get(t, unk) for t in tokens]

    @classmethod
    def build(cls, token_lists: list[list[str]]) -> "Vocab":
        counts = Counter(t for tokens in token_lists for t in tokens)
        vocab_tokens = [PAD_TOKEN, UNK_TOKEN] + [
            tok for tok, freq in counts.most_common(MAX_VOCAB_SIZE)
            if freq >= MIN_TOKEN_FREQ
        ]
        return cls({tok: i for i, tok in enumerate(vocab_tokens)})

    def to_json(self) -> dict:
        return {"token_to_idx": self.token_to_idx}

    @classmethod
    def from_json(cls, data: dict) -> "Vocab":
        return cls(data["token_to_idx"])


class WebpageScoreDataset(Dataset):
    """Each item: (token_id_tensor, score in [0, 100])."""

    def __init__(self, pairs: list[tuple[list[str], float]], vocab: Vocab):
        self.samples = [(vocab.encode(tokens), score) for tokens, score in pairs]

    def __len__(self) -> int:
        return len(self.samples)

    def __getitem__(self, idx: int):
        ids, score = self.samples[idx]
        return torch.tensor(ids, dtype=torch.long), torch.tensor(score, dtype=torch.float32)


def collate_batch(batch):
    """Pad a batch of variable-length token sequences to the same length."""
    sequences, scores = zip(*batch)
    lengths = torch.tensor([len(s) for s in sequences], dtype=torch.long)
    padded = torch.nn.utils.rnn.pad_sequence(sequences, batch_first=True, padding_value=0)
    return padded, lengths, torch.stack(scores)
