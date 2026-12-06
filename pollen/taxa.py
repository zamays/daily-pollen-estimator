"""Pollen types (taxa), the column codes each data source uses, and allergy levels."""

from __future__ import annotations

from bisect import bisect_right
from enum import Enum

LEVEL_NAMES = ("none", "low", "moderate", "high", "very high")


class Taxon(Enum):
    """A pollen type measured by MeteoSwiss.

    The value is the MeteoSwiss daily-mean column code (6 UTC to 6 UTC the next day).
    """

    ALDER = "kaalnud0"
    BIRCH = "kabetud0"
    HAZEL = "kacoryd0"
    BEECH = "kafagud0"
    ASH = "kafraxd0"
    OAK = "kaquerd0"
    GRASS = "khpoacd0"

    @classmethod
    def from_name(cls, name: str) -> "Taxon":
        """Look up a taxon by its English name, case-insensitively (e.g. ``"birch"``)."""
        try:
            return cls[name.strip().upper()]
        except KeyError:
            valid = ", ".join(t.name.lower() for t in cls)
            raise ValueError(f"Unknown taxon {name!r}. Choose one of: {valid}") from None

    @property
    def label(self) -> str:
        """Lower-case English name, e.g. ``"birch"``."""
        return self.name.lower()

    @property
    def thresholds(self) -> tuple[int, int, int, int]:
        """Lower bounds (pollen/m³, daily mean) of the low, moderate, high and very high levels."""
        return THRESHOLDS[self]

    @property
    def gdd_base(self) -> float:
        """Base temperature (°C) for growing degree days that drive this taxon's flowering."""
        return GDD_BASE[self]

    def level(self, value: float) -> int:
        """Allergy level 0–4 (see ``LEVEL_NAMES``) for a daily mean concentration.

        A value below 1 grain/m³ is level 0 ("none"). Each threshold is the first value
        of its level, so ``value == threshold`` belongs to the higher level.
        """
        return bisect_right(self.thresholds, value)


# MeteoSwiss "Threshold values for pollen load classes of allergenic pollen types" (2024-01-10).
THRESHOLDS: dict[Taxon, tuple[int, int, int, int]] = {
    Taxon.HAZEL: (1, 11, 70, 250),
    Taxon.ALDER: (1, 11, 70, 250),
    Taxon.ASH: (1, 11, 100, 350),
    Taxon.BIRCH: (1, 11, 70, 300),
    Taxon.OAK: (1, 50, 130, 400),
    Taxon.BEECH: (1, 50, 130, 400),
    Taxon.GRASS: (1, 20, 50, 150),
}

# Early winter bloomers respond to warmth just above freezing; later taxa to warmer days.
# These are simple fixed choices, not tuned.
GDD_BASE: dict[Taxon, float] = {
    Taxon.HAZEL: 0.0,
    Taxon.ALDER: 0.0,
    Taxon.BIRCH: 5.0,
    Taxon.ASH: 5.0,
    Taxon.OAK: 5.0,
    Taxon.BEECH: 5.0,
    Taxon.GRASS: 5.0,
}

# Taxa that the CAMS public forecast also covers (Open-Meteo hourly variable names).
CAMS_VARIABLES: dict[Taxon, str] = {
    Taxon.ALDER: "alder_pollen",
    Taxon.BIRCH: "birch_pollen",
    Taxon.GRASS: "grass_pollen",
}
