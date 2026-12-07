"""Dashboard action extraction.

Tableau stores the *declared* action (source sheet, command, target dashboard)
under <actions>, but which sheets actually receive the filter - and on which
field - is only visible from the per-worksheet <filter> elements that carry a
`user:ui-action-filter` reference back to the action. We record both, and the
effective targets cite the worksheet filter as evidence.
"""
from __future__ import annotations

from .parse_workbook import TwbDocument, to_bool
from .schema import Action, ActionTarget, Datasource, Worksheet

COMMAND_BEHAVIOR = {
    "tsc:tsl-filter": "filter",
    "tsc:brush": "highlight",
    "tsc:browse": "url",
    "tsc:change-parameter": "parameter",
    "tsc:update-set": "set",
}


def extract_actions(doc: TwbDocument, worksheets: list[Worksheet], datasources: list[Datasource]) -> list[Action]:
    group_levels = {(ds.datasource_id, g.name): g.level for ds in datasources for g in ds.action_groups}
    out = []
    for a in doc.root.findall("./actions/action"):
        src, act, cmd = a.find("source"), a.find("activation"), a.find("command")
        params = {p.get("name"): p.get("value") for p in cmd.findall("param")} if cmd is not None else {}
        excluded = [s for s in (params.get("exclude") or "").split(",") if s]
        name = a.get("name")

        targets = []
        for ws in worksheets:
            for f in ws.filters:
                if f.action_name == name:
                    level = group_levels.get((f.field.datasource, f"[{f.field.instance}]"))
                    targets.append(ActionTarget(worksheet=ws.name, filter_field=f.field,
                                                level=level, evidence=f.source))
        command = cmd.get("command") if cmd is not None else None
        out.append(Action(
            name=name, caption=a.get("caption"),
            activation=act.get("type") if act is not None else None,
            auto_clear=to_bool(act.get("auto-clear")) if act is not None else None,
            source_dashboard=src.get("dashboard") if src is not None else None,
            source_worksheet=src.get("worksheet") if src is not None else None,
            source_type=src.get("type") if src is not None else None,
            command=command, behavior=COMMAND_BEHAVIOR.get(command or "", "unknown"),
            params=params, target_dashboard=params.get("target"), excluded_sheets=excluded,
            field_mapping="all" if params.get("special-fields") == "all" else "selected",
            effective_targets=targets, source=doc.ref(a)))
    return out
