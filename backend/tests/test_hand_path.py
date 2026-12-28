import numpy as np

from amanuensis.hand_path import cheapest_path, regrets

COSTS = [np.array([0.0, 1.0]), np.array([5.0, 0.0]), np.array([0.0, 1.0])]
STICKY = [np.array([[0.0, 2.0], [2.0, 0.0]])] * 2


def test_takes_the_path_that_costs_least_in_all() -> None:
    assert cheapest_path(COSTS, STICKY) == [1, 1, 1]


def test_changes_when_changing_is_cheap() -> None:
    assert cheapest_path(COSTS, [move / 4 for move in STICKY]) == [0, 1, 0]


def test_the_best_path_leaves_no_regret() -> None:
    lost = regrets(COSTS, STICKY)

    assert [cost[1] for cost in lost] == [0, 0, 0]


def test_regret_is_what_another_choice_would_add_to_the_whole_path() -> None:
    lost = regrets(COSTS, STICKY)

    assert np.allclose([cost[0] for cost in lost], [1, 3, 1])


def test_a_path_can_be_one_step_long() -> None:
    assert cheapest_path([np.array([3.0, 1.0])], []) == [1]
    assert np.allclose(regrets([np.array([3.0, 1.0])], [])[0], [2, 0])
