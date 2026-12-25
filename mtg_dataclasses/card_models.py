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
    card_name: str = ""
    mana_cost: str = ""
    type_line: str = ""
    oracle_text: str = ""
    loyalty: Optional[int] = None

    @property
    def is_creature(self) -> bool:
        return self.primary_type == "Creature" or "Creature" in self.type_tags

    @property
    def is_land(self) -> bool:
        return self.primary_type == "Land" or "Land" in self.type_tags

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)

    def render_text_card(self, width: int = 56) -> str:
        """Render a clean ASCII card frame preview for CLI / inspection."""
        import textwrap

        inner = width - 4
        border = "+" + "-" * (width - 2) + "+"
        title = self.card_name or f"Unnamed {self.primary_type}"
        cost = self.mana_cost or ""
        gap = max(1, inner - len(title) - len(cost))
        header = f"{title}{' ' * gap}{cost}"[:inner]

        tline = self.type_line or self.primary_type
        rarity_tag = self.rarity_name[:1].upper()
        t_gap = max(1, inner - len(tline) - len(rarity_tag))
        type_row = f"{tline}{' ' * t_gap}{rarity_tag}"[:inner]

        lines = [border, f"| {header:<{inner}} |", border, f"| {type_row:<{inner}} |", border]
        body = self.oracle_text.strip()
        if body:
            for raw_line in body.split("\n"):
                for wrapped in textwrap.wrap(raw_line, width=inner) or [""]:
                    lines.append(f"| {wrapped:<{inner}} |")
        else:
            lines.append(f"| {'(vanilla)':<{inner}} |")

        footer = ""
        if self.is_creature and self.power is not None and self.toughness is not None:
            footer = f"{self.power}/{self.toughness}"
        elif self.loyalty is not None:
            footer = f"Loyalty: {self.loyalty}"
        if footer:
            lines.append(f"| {footer:>{inner}} |")
        lines.append(border)
        return "\n".join(lines)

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

        def _opt_str(val) -> str:
            if val is None or (isinstance(val, float) and pd.isna(val)):
                return ""
            return str(val)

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
            card_name=_opt_str(row.get("card_name", "")),
            mana_cost=_opt_str(row.get("mana_cost", "")),
            type_line=_opt_str(row.get("type_line", "")),
            oracle_text=_opt_str(row.get("oracle_text", "")),
            loyalty=_opt_int(row.get("loyalty")),
        )
