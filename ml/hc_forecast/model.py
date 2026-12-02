import torch
from torch import nn

from .features import HORIZON, N_FEATURES, QUANTILES


class GRUForecaster(nn.Module):
    """Global multi-series GRU with commodity + market embeddings and quantile outputs.

    input  x: [B, WINDOW, N_FEATURES], commodity id [B], market id [B]
    output    [B, HORIZON, len(QUANTILES)] — predicted change in standardized log modal price
    """

    def __init__(self, n_commodities: int, n_markets: int, hidden: int = 64, layers: int = 2,
                 dropout: float = 0.2, emb_c: int = 4, emb_m: int = 8, n_features: int = N_FEATURES):
        super().__init__()
        self.emb_c = nn.Embedding(n_commodities, emb_c)
        self.emb_m = nn.Embedding(n_markets, emb_m)
        self.gru = nn.GRU(n_features + emb_c + emb_m, hidden, num_layers=layers, batch_first=True,
                          dropout=dropout if layers > 1 else 0.0)
        self.head = nn.Sequential(nn.Linear(hidden, hidden), nn.ReLU(), nn.Dropout(dropout),
                                  nn.Linear(hidden, HORIZON * len(QUANTILES)))

    def forward(self, x, c, m):
        B, T, _ = x.shape
        e = torch.cat([self.emb_c(c), self.emb_m(m)], dim=-1).unsqueeze(1).expand(B, T, -1)
        out, _ = self.gru(torch.cat([x, e], dim=-1))
        q = self.head(out[:, -1]).view(B, HORIZON, len(QUANTILES))
        # enforce non-crossing quantiles: p10 <= p50 <= p90
        mid = q[..., 1:2]
        lo = mid - nn.functional.softplus(q[..., 0:1])
        hi = mid + nn.functional.softplus(q[..., 2:3])
        return torch.cat([lo, mid, hi], dim=-1)


def pinball_loss(pred, target, mask):
    """pred [B,H,Q], target [B,H], mask [B,H] (only real observations count)."""
    qs = torch.tensor(QUANTILES, device=pred.device).view(1, 1, -1)
    diff = target.unsqueeze(-1) - pred
    loss = torch.maximum(qs * diff, (qs - 1) * diff)
    m = mask.unsqueeze(-1).float()
    return (loss * m).sum() / (m.sum() * len(QUANTILES)).clamp(min=1)
