"""Dataclass definitions for generated MTG cards."""

from dataclasses import asdict, dataclass, field
from typing import Any, Optional
import pandas as pd

from utils.feature_extraction_utils import parse_list_field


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
    colors: list[str] = field(default_factory=list)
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
        from models.color_model import parse_color_key

        def _opt_int(val) -> Optional[int]:
            if val is None or pd.isna(val):
                return None
            return int(val)

        def _opt_float(val) -> Optional[float]:
            if val is None or pd.isna(val):
                return None
            return float(val)

        color_str = None if pd.isna(row.get("color")) else str(row.get("color"))
        raw_colors = row.get("colors")
        if raw_colors is not None and not (isinstance(raw_colors, float) and pd.isna(raw_colors)):
            colors_list = parse_list_field(raw_colors)
        elif color_str:
            try:
                colors_list = parse_color_key(color_str)
            except ValueError:
                colors_list = []
        else:
            colors_list = []

        return cls(
            set_name=str(row["set_name"]),
            rarity_name=str(row["rarity_name"]),
            primary_type=str(row["primary_type"]),
            cmc=int(row["cmc"]),
            cmc_bin=str(row["cmc_bin"]),
            combo_key=str(row.get("combo_key", "none")),
            type_tags=parse_list_field(row.get("type_tags", [])),
            color=color_str,
            colors=colors_list,
            power=_opt_int(row.get("power")),
            toughness=_opt_int(row.get("toughness")),
            stats=_opt_int(row.get("stats")),
            keywords=parse_list_field(row.get("keywords", [])),
            abilities=parse_list_field(row.get("abilities", [])),
            kit_stat_cost=_opt_float(row.get("kit_stat_cost")),
        )
