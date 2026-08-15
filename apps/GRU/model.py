"""GRU-based regressor: predicts a webpage's test score (0-100) from its
tokenized HTML."""

import torch
import torch.nn as nn


class GRUScorePredictor(nn.Module):
    def __init__(
        self,
        vocab_size: int,
        embed_dim: int = 64,
        hidden_dim: int = 128,
        num_layers: int = 1,
        dropout: float = 0.2,
    ):
        super().__init__()
        self.embedding = nn.Embedding(vocab_size, embed_dim, padding_idx=0)
        self.gru = nn.GRU(
            input_size=embed_dim,
            hidden_size=hidden_dim,
            num_layers=num_layers,
            batch_first=True,
            dropout=dropout if num_layers > 1 else 0.0,
        )
        self.dropout = nn.Dropout(dropout)
        self.fc = nn.Linear(hidden_dim, 1)

    def forward(self, token_ids: torch.Tensor, lengths: torch.Tensor) -> torch.Tensor:
        embedded = self.embedding(token_ids)  # (batch, seq_len, embed_dim)

        packed = nn.utils.rnn.pack_padded_sequence(
            embedded, lengths.cpu(), batch_first=True, enforce_sorted=False
        )
        _, hidden = self.gru(packed)   # hidden: (num_layers, batch, hidden_dim)

        last_layer_hidden = hidden[-1]                 # (batch, hidden_dim)
        out = self.fc(self.dropout(last_layer_hidden))  # (batch, 1)
        return out.squeeze(-1)                          # (batch,) predicted score
