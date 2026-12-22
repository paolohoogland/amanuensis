import pytest

from amanuensis.domain.beats import Beats


def test_a_song_must_last() -> None:
    with pytest.raises(ValueError, match="duration"):
        Beats((), (), duration=0.0)
