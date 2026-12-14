from . import gdc_county, gdc_friday
from .base import Obs, Parsed, ParseError

PARSERS = {
    "gdc_friday_mo02": gdc_friday.parse,
    "gdc_county_releases": gdc_county.parse,
}