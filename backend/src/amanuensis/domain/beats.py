from dataclasses import dataclass


@dataclass(frozen=True)
class Beats:
    times: tuple[float, ...]
    downbeats: tuple[float, ...]
    duration: float

    def __post_init__(self) -> None:
        if self.duration <= 0:
            raise ValueError(f"Song duration {self.duration} is not positive")
