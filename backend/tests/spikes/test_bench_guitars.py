import numpy as np
import pytest
from bench_guitars import SONGS, nothing, second_take, today
from bench_split_songs import RATE
from guitar_songs import TONES

from tests.strums import level, placed, strums


@pytest.mark.parametrize("name", SONGS)
def test_every_song_lasts_equally_long(name: str) -> None:
    assert sum(moment.seconds for moment in SONGS[name].song) == 100


@pytest.mark.parametrize("name", SONGS)
def test_every_guitar_has_a_tone_and_plays(name: str) -> None:
    case = SONGS[name]
    guitars = {len(moment.guitars) for moment in case.song}

    assert guitars == {len(case.tones)}
    assert set(case.tones) <= set(TONES)
    assert all(any(places) for places in zip(*(m.guitars for m in case.song), strict=True))


def test_a_second_take_is_the_same_part_played_again() -> None:
    first = np.tile(strums(1), 5).astype(float)
    notes = [(start, start + 0.5, 60) for start in np.arange(0.5, 19.5, 0.5)]

    again = second_take(first, notes, np.random.default_rng(0))

    assert len(again) == len(first)
    assert level(again) == pytest.approx(level(0.05 * np.ones(1)), abs=1)
    assert abs(np.corrcoef(first, again)[0, 1]) < 0.9


def test_doing_nothing_gives_the_whole_stem_back() -> None:
    stem = placed(strums(1), 0.0)

    (part,) = nothing(stem, RATE)

    assert np.array_equal(part, stem)


def test_a_song_with_one_guitar_stays_whole_today() -> None:
    stem = placed(strums(1), 0.2)

    (part,) = today(stem, RATE)

    assert np.array_equal(part, stem)
