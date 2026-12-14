from dataclasses import dataclass, field
from datetime import date


class ParseError(Exception):
    pass


@dataclass
class Obs:
    metric: str
    period: str
    value: float | None
    county_fips: str | None = None     # None = statewide


@dataclass
class Parsed:
    parser_version: str
    observations: list[Obs] = field(default_factory=list)
    published_date: date | None = None