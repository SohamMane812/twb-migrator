from pathlib import Path

import pytest

from extractor import build_workbook, load_twb

ROOT = Path(__file__).resolve().parents[1]
BA_TWB = ROOT / "inputs" / "British Airways Reviews.twb"
BA_INVENTORY = ROOT / "inputs" / "british_airways_twb_inventory.json"
SYNTHETIC_TWB = ROOT / "tests" / "fixtures" / "SYNTHETIC_generic_layout.twb"
ALL_TWBS = [p for p in (BA_TWB, SYNTHETIC_TWB)]  # Phase 1 invariants (unchanged)

# Phase 2: layout invariants run against the real workbook and every synthetic fixture
FIXTURES = ROOT / "tests" / "fixtures"
SYN_TILED = FIXTURES / "SYNTHETIC_tiled_root_floating.twb"
SYN_EDGE = FIXTURES / "SYNTHETIC_layout_edge_cases.twb"
SYN_PIXELS = FIXTURES / "SYNTHETIC_pixels_automatic.twb"
LAYOUT_TWBS = [BA_TWB, SYNTHETIC_TWB, SYN_TILED, SYN_EDGE, SYN_PIXELS]
SCHEMA_DIR = ROOT / "schemas"


def build_all(path, canvas=None):
    """Phase 1 IR + Phase 2 layout for one TWB."""
    from extractor.layout import build_layout
    wb = build_workbook(path)
    doc = load_twb(path)
    return (wb, doc, *build_layout(doc, wb, canvas))


@pytest.fixture(scope="session")
def ba_wb():
    if not BA_TWB.exists():
        pytest.skip("British Airways Reviews.twb not present in inputs/")
    return build_workbook(BA_TWB)


@pytest.fixture(scope="session")
def ba_doc():
    return load_twb(BA_TWB)


@pytest.fixture(scope="session")
def ba_dash(ba_wb):
    return ba_wb.dashboards[0]


# Phase 3: query engine fixtures
SYN_SALES = FIXTURES / "SYNTHETIC_sales_semantics.twb"
SYN_SALES_DATA = FIXTURES / "SYNTHETIC_sales_data"  # hand-written synthetic CSVs, see README.txt there
SYN_CUSTOM = FIXTURES / "SYNTHETIC_custom_sql_join.twb"
QUERY_TWBS = [BA_TWB, SYN_SALES, SYN_CUSTOM]


def build_queries_for(path, data_dir=None):
    """Phase 1 + 2 + 3 for one TWB, in memory."""
    from extractor.layout import build_layout
    from compiler.build import build_queries
    wb = build_workbook(path)
    doc = load_twb(path)
    layout = build_layout(doc, wb)[0]
    execution = "synthetic-fixture" if data_dir is not None else "user-supplied"
    return (wb, doc, layout, *build_queries(wb, layout, data_dir, execution_data=execution))


# Phase 4: backend workspaces (built in a temp folder; never touches output/)
def build_pipeline_outputs(twb, out_dir):
    """Run Phases 1-3 for one TWB into out_dir, exactly as the CLIs do."""
    import contextlib
    import io
    from compiler.__main__ import main as compiler_main
    from extractor.__main__ import main as extractor_main
    with contextlib.redirect_stdout(io.StringIO()):
        assert extractor_main([str(twb), "-o", str(out_dir)]) == 0
        assert compiler_main([str(out_dir)]) == 0
    return out_dir


@pytest.fixture(scope="session")
def pipeline_outputs(tmp_path_factory):
    root = tmp_path_factory.mktemp("pipeline")
    return {"ba": build_pipeline_outputs(BA_TWB, root / "ba"),
            "sales": build_pipeline_outputs(SYN_SALES, root / "sales")}


@pytest.fixture
def backend_workspace(tmp_path, pipeline_outputs):
    """A config with BA (no data) and the synthetic workbook (copied synthetic data, label synthetic-fixture)."""
    import json
    import shutil
    data = tmp_path / "data"
    shutil.copytree(SYN_SALES_DATA, data / "sales")
    (data / "ba").mkdir()
    cfg = {"workbooks": [
        {"id": "ba", "output_dir": str(pipeline_outputs["ba"]), "data_dir": "data/ba", "data_label": "user-supplied"},
        {"id": "sales", "output_dir": str(pipeline_outputs["sales"]), "data_dir": "data/sales",
         "data_label": "synthetic-fixture"}],
        "cache_dir": "cache", "default_limit": 100, "max_rows": 500}
    path = tmp_path / "backend_config.json"
    path.write_text(json.dumps(cfg), encoding="utf-8")
    return {"config": path, "root": tmp_path, "data": data, "cfg": cfg}


@pytest.fixture
def client(backend_workspace):
    from fastapi.testclient import TestClient
    from backend.app import create_app
    with TestClient(create_app(str(backend_workspace["config"]))) as c:
        yield c
