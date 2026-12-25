"""Dataclass definitions for generated MTG cards."""

from dataclasses import asdict, dataclass, field
from typing import Any, Optional
import pandas as pd

from utils.feature_extraction_utils import ensure_list_tags


@dataclass
class GeneratedCard:
    set_name: str
    rarity_name: str
    primary_type: str
    cmc: int
    cmc_bin: str
    combo_key: str = "none"
    type_tags: list[str] = field(default_factory=list)
    color: Optional[str] = None
    power: Optional[int] = None
    toughness: Optional[int] = None
    stats: Optional[int] = None
    keywords: list[str] = field(default_factory=list)
    abilities: list[str] = field(default_factory=list)
    kit_stat_cost: Optional[float] = None

    @property
    def is_creature(self) -> bool:
        return self.primary_type == "Creature" or "Creature" in self.type_tags

    @property
    def is_land(self) -> bool:
        return self.primary_type == "Land" or "Land" in self.type_tags

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)

    @classmethod
    def from_row(cls, row: Any) -> "GeneratedCard":
        def _opt_int(val) -> Optional[int]:
            if val is None or pd.isna(val):
                return None
            return int(val)

        def _opt_float(val) -> Optional[float]:
            if val is None or pd.isna(val):
                return None
            return float(val)

        return cls(
            set_name=str(row["set_name"]),
            rarity_name=str(row["rarity_name"]),
            primary_type=str(row["primary_type"]),
            cmc=int(row["cmc"]),
            cmc_bin=str(row["cmc_bin"]),
            combo_key=str(row.get("combo_key", "none")),
            type_tags=ensure_list_tags(row.get("type_tags", [])),
            color=None if pd.isna(row.get("color")) else str(row.get("color")),
            power=_opt_int(row.get("power")),
            toughness=_opt_int(row.get("toughness")),
            stats=_opt_int(row.get("stats")),
            keywords=list(row.get("keywords", [])) if isinstance(row.get("keywords"), list) else [],
            abilities=list(row.get("abilities", [])) if isinstance(row.get("abilities"), list) else [],
            kit_stat_cost=_opt_float(row.get("kit_stat_cost")),
        )
