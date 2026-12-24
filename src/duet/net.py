"""Small independently initialized encoders with a symmetric paired contrastive loss."""

import torch
from torch import nn
from torch.nn import functional as F


class Encoder(nn.Module):
    def __init__(self):
        super().__init__()
        self.features = nn.Sequential(
            nn.Conv2d(1, 12, 5, stride=2, padding=2, bias=False),
            nn.BatchNorm2d(12),
            nn.SiLU(),
            nn.Conv2d(12, 24, 3, stride=2, padding=1, bias=False),
            nn.BatchNorm2d(24),
            nn.SiLU(),
            nn.Conv2d(24, 40, 3, stride=2, padding=1, bias=False),
            nn.BatchNorm2d(40),
            nn.SiLU(),
            nn.Conv2d(40, 48, 3, stride=2, padding=1, bias=False),
            nn.BatchNorm2d(48),
            nn.SiLU(),
        )
        self.head = nn.Linear(48 * 4 * 4, 64)

    def forward(self, images):
        features = self.features(images).flatten(start_dim=1)
        return F.normalize(self.head(features), dim=1)


def paired_loss(first, second):
    # Exactly one positive per row. The sampler draws identities without replacement.
    logits = (first @ second.T) / 0.10
    labels = torch.arange(len(first), device=first.device)
    return (F.cross_entropy(logits, labels) + F.cross_entropy(logits.T, labels)) / 2
