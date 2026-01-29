from dataclasses import dataclass

@dataclass
class Constraint:
    type: str
    values: list[str| int]

@dataclass
class SetTemplateVariable:
    rarity_ditribution: list[str]
    mana_values: list[int]
    keywords_frequency: dict[str, int]  
    stat_distribution: dict[str, tuple[int, int]]
    removal_density: float

@dataclass
class RequestRequirements:
    artist_name: str
    art_uris: list[str]
    constraints : list[Constraint]
    set_template_variables: SetTemplateVariable