import numpy as np

from amanuensis.repeats import likeness

PHRASE = [{60}, {62}, {64}, {65}]


def test_every_chord_is_like_itself() -> None:
    alike = likeness([*PHRASE, {70}, {71}])

    assert np.allclose(np.diag(alike), 1)


def test_works_the_same_in_both_directions() -> None:
    alike = likeness([*PHRASE, {70}, *PHRASE, {71}])

    assert np.allclose(alike, alike.T)


def test_the_start_of_a_phrase_is_known_by_what_follows() -> None:
    alike = likeness([{40}, {41}, *PHRASE * 2, {50}, {51}, *PHRASE * 2])

    assert alike[2, 12] == 1


def test_the_end_of_a_phrase_is_known_by_what_came_before() -> None:
    alike = likeness([*PHRASE * 2, {40}, {41}, *PHRASE * 2, {50}, {51}])

    assert alike[7, 17] == 1


def test_a_missing_note_makes_a_phrase_a_little_less_alike() -> None:
    alike = likeness([*PHRASE * 2, {40}, *PHRASE, *PHRASE[1:], {41}])

    assert 0.4 < alike[0, 9] < 1


def test_other_surroundings_are_not_alike() -> None:
    alike = likeness([{60}, {62}, {64}, {70}, {72}, {74}])

    assert alike[0, 5] == 0
