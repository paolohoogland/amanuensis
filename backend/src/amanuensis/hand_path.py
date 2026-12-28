import numpy as np

Costs = list[np.ndarray]


def cheapest_path(costs: Costs, moves: Costs) -> list[int]:
    ahead = _costs_ahead(costs, moves)
    path = [int((costs[0] + ahead[0]).argmin())]
    for cost, move, rest in zip(costs[1:], moves, ahead[1:], strict=True):
        path.append(int((move[path[-1]] + cost + rest).argmin()))
    return path


def regrets(costs: Costs, moves: Costs) -> Costs:
    ahead = _costs_ahead(costs, moves)
    behind = _costs_ahead(costs[::-1], [move.T for move in moves[::-1]])[::-1]
    totals = [
        before + cost + after for before, cost, after in zip(behind, costs, ahead, strict=True)
    ]
    return [total - total.min() for total in totals]


def _costs_ahead(costs: Costs, moves: Costs) -> Costs:
    ahead = [np.zeros(len(costs[-1]))]
    for cost, move in zip(costs[:0:-1], moves[::-1], strict=True):
        ahead.append((move + cost + ahead[-1]).min(axis=1))
    return ahead[::-1]
