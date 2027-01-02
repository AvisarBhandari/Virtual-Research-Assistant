# Reciprocal Rank Fusion: merge several ranked lists into one.

# Each list gives an item 1 / (k + rank) points; 
# the points are added up. 
# Using ranks instead of raw scores matters because BM25 scores (0..30) and 
# cosine similarities (0..1) cannot be compared or added directly.


from collections import defaultdict
from typing import Hashable

RRF_K = 60   # the value from the original paper; a larger k flattens the differences


def reciprocal_rank_fusion(
    rankings: list[list[Hashable]], k: int = RRF_K
) -> list[tuple[Hashable, float]]:
    """rankings: best-first lists of item ids -> [(id, fused score)], best first."""
    scores: dict[Hashable, float] = defaultdict(float)
    first_seen: dict[Hashable, int] = {}
    for ranking in rankings:
        for rank, item in enumerate(ranking, start=1):
            scores[item] += 1.0 / (k + rank)
            first_seen.setdefault(item, len(first_seen))
    return sorted(scores.items(), key=lambda pair: (-pair[1], first_seen[pair[0]]))