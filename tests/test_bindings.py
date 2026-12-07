"""Runtime binding: values are validated, typed and never formatted into SQL."""
import datetime as dt

import pytest

from compiler.bindings import BindingError, bind
from compiler.query_schema import RuntimeParameter

SPECS = [
    RuntimeParameter(name="p", kind="tableau_parameter", sql_type="VARCHAR", default="A", allowed_values=["A", "B"],
                     owner="[Parameters].[P]"),
    RuntimeParameter(name="f_all", kind="filter_all", sql_type="BOOLEAN", default=True, owner="f"),
    RuntimeParameter(name="f_values", kind="filter_values", sql_type="VARCHAR[]", default=[], owner="f"),
    RuntimeParameter(name="d_min", kind="range_min", sql_type="DATE", default="2024-01-01", nullable=True, owner="d"),
    RuntimeParameter(name="n", kind="tableau_parameter", sql_type="BIGINT", default=3, owner="[Parameters].[N]"),
]


def test_defaults_and_coercion():
    b = bind(SPECS)
    assert b == {"p": "A", "f_all": True, "f_values": [], "d_min": dt.date(2024, 1, 1), "n": 3}
    b = bind(SPECS, {"p": "B", "f_values": ["x", "y"], "d_min": None})
    assert (b["p"], b["f_values"], b["d_min"]) == ("B", ["x", "y"], None)


@pytest.mark.parametrize("values", [
    {"p": "C"},                       # outside allowed list
    {"p": 1},                         # wrong type
    {"f_all": "true"},                # string is not a boolean
    {"f_values": "x"},                # scalar instead of list
    {"f_values": ["x", None]},        # null inside list
    {"f_values": None},               # list may not be null
    {"d_min": "2024/01/01"},          # not ISO
    {"n": 2.5},                       # not an integer
    {"n": True},                      # bool is not an integer
    {"unknown": 1},                   # undeclared name
])
def test_rejections(values):
    with pytest.raises(BindingError):
        bind(SPECS, values)
