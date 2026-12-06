"""Pollen types (taxa) and the column codes each data source uses for them."""

from enum import Enum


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


# Taxa that the CAMS forecast also covers (Open-Meteo variable names).
CAMS_VARIABLES = {
    Taxon.ALDER: "alder_pollen",
    Taxon.BIRCH: "birch_pollen",
    Taxon.GRASS: "grass_pollen",
}
