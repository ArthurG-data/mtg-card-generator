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
    flavor_text: str = ""
    art_prompt: str = ""
    archetype_tag: str = ""
    collector_number: str = ""
    is_signpost: bool = False

    @property
    def is_creature(self) -> bool:
        return self.primary_type == "Creature" or "Creature" in self.type_tags

    @property
    def is_vehicle(self) -> bool:
        return "Vehicle" in self.type_tags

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
        if cost:
            max_title = max(1, inner - len(cost) - 1)
            if len(title) > max_title:
                title = title[: max(1, max_title - 3)] + "..." if max_title >= 4 else title[:max_title]
            gap = max(1, inner - len(title) - len(cost))
            header = f"{title}{' ' * gap}{cost}"
        else:
            header = title[:inner]

        tline = self.type_line or self.primary_type
        rarity_tag = self.rarity_name[:1].upper()
        max_tline = max(1, inner - len(rarity_tag) - 1)
        if len(tline) > max_tline:
            tline = tline[: max(1, max_tline - 3)] + "..." if max_tline >= 4 else tline[:max_tline]
        t_gap = max(1, inner - len(tline) - len(rarity_tag))
        type_row = f"{tline}{' ' * t_gap}{rarity_tag}"

        lines = [border, f"| {header:<{inner}} |", border, f"| {type_row:<{inner}} |", border]
        body = self.oracle_text.strip()
        if body:
            for raw_line in body.split("\n"):
                for wrapped in textwrap.wrap(raw_line, width=inner) or [""]:
                    lines.append(f"| {wrapped:<{inner}} |")
        else:
            lines.append(f"| {'(vanilla)':<{inner}} |")

        flav = self.flavor_text.strip()
        if flav:
            lines.append(f"| {'':<{inner}} |")
            for raw_line in flav.split("\n"):
                for wrapped in textwrap.wrap(raw_line, width=inner) or [""]:
                    lines.append(f"| {wrapped:<{inner}} |")

        footer = ""
        if (self.is_creature or self.is_vehicle) and self.power is not None and self.toughness is not None:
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

        def _is_scalar_missing(val: Any) -> bool:
            if val is None:
                return True
            if isinstance(val, (list, tuple, dict, set)):
                return False
            try:
                res = pd.isna(val)
                return bool(res) if isinstance(res, (bool, pd.BooleanDtype)) or getattr(res, "ndim", 0) == 0 else False
            except (TypeError, ValueError):
                return False

        def _opt_int(val) -> Optional[int]:
            if _is_scalar_missing(val):
                return None
            return int(val)

        def _opt_float(val) -> Optional[float]:
            if _is_scalar_missing(val):
                return None
            return float(val)

        def _opt_str(val) -> str:
            if _is_scalar_missing(val):
                return ""
            return str(val)

        def _opt_bool(val) -> bool:
            if _is_scalar_missing(val):
                return False
            if isinstance(val, str):
                return val.strip().lower() in ("true", "1", "yes")
            return bool(val)

        raw_color = row.get("color")
        color_str = None if _is_scalar_missing(raw_color) else str(raw_color)
        raw_colors = row.get("colors")
        if not _is_scalar_missing(raw_colors):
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
            flavor_text=_opt_str(row.get("flavor_text", "")),
            art_prompt=_opt_str(row.get("art_prompt", "")),
            archetype_tag=_opt_str(row.get("archetype_tag", "")),
            collector_number=_opt_str(row.get("collector_number", "")),
            is_signpost=_opt_bool(row.get("is_signpost", False)),
        )
