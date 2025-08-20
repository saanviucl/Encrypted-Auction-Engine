from typing import List, Tuple

def vickrey_winner(adjusted: List[Tuple[str, float]]):
    if not adjusted:
        return [], 0.0
    ranked = sorted(adjusted, key=lambda x: x[1], reverse=True)
    winner = [ranked[0][0]]
    if len(ranked) >= 2:
        price = ranked[1][1]
    else:
        price = ranked[0][1]  # fallback when only one bid
    return winner, float(price)

def k_unit_uniform(adjusted: List[Tuple[str, float]], k: int):
    if not adjusted:
        return [], 0.0
    ranked = sorted(adjusted, key=lambda x: x[1], reverse=True)
    winners = [b for b,_ in ranked[:k]]
    if len(ranked) >= k+1:
        price = ranked[k][1]
    else:
        price = ranked[min(len(ranked)-1, k-1)][1]  # fallback to lowest winner
    return winners, float(price)