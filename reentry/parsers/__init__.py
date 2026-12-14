from . import census_population, gdc_county, gdc_friday, gdc_reconviction
from .base import Obs, Parsed, ParseError

PARSERS = {
    "gdc_friday_mo02": gdc_friday.parse,
    "gdc_county_releases": gdc_county.parse,
    "gdc_reconviction_3yr": gdc_reconviction.parse,
    "census_county_population": census_population.parse,
}