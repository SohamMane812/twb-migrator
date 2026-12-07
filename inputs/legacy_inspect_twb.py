"""Inspect Tableau TWB and produce traceable JSON inventory.

Usage: python inspect_twb.py path/to/workbook.twb -o twb_inventory.json
Requires lxml. XML parsing disables external entities and network access.
This is an inspection tool, not a full Tableau interpreter.
"""
from __future__ import annotations
import argparse
import json
from pathlib import Path
from lxml import etree


def inspect_twb(path: Path) -> dict:
    parser = etree.XMLParser(resolve_entities=False, no_network=True, load_dtd=False, remove_blank_text=False)
    tree = etree.parse(str(path), parser=parser)
    root = tree.getroot()
    if root.tag != 'workbook':
        raise ValueError(f'Expected Tableau <workbook>, found <{root.tag}>')

    def trace(element):
        return tree.getpath(element)

    def formats(element):
        return [dict(f.attrib, element=e.get('element', '')) for e in element.findall('.//style-rule') for f in e.findall('format')]

    def zone(z):
        type_v2 = z.get('type-v2')
        kind = 'worksheet' if z.get('name') and type_v2 is None else (type_v2 or 'unknown')
        layout_raw = {a: int(z.get(a)) for a in ('x', 'y', 'w', 'h') if z.get(a) is not None}
        geo = {a: round(v / 100000, 7) for a, v in layout_raw.items()}
        return {
            'zone_id': z.get('id'), 'kind': kind, 'worksheet': z.get('name') if kind == 'worksheet' else None,
            'type_v2': type_v2, 'attributes': dict(z.attrib),
            'layout_raw': layout_raw, 'layout_fraction': geo,
            'text': ''.join(z.xpath('./formatted-text/run/text()')).strip() or None,
            'style': formats(z), 'children': [zone(c) for c in z.findall('./zone')], 'source_xpath': trace(z)
        }

    params = []
    data_sources = []
    for ds in root.findall('./datasources/datasource'):
        for c in ds.findall('./column[@param-domain-type]'):
            params.append({'name':c.get('caption') or c.get('name'), 'field':c.get('name'),
                           'default':c.get('value'), 'values':[m.get('value') for m in c.findall('./members/member')],
                           'source_xpath':trace(c)})
        tables = []
        seen = set()
        for relation in ds.findall('./connection/relation/relation[@type="table"]'):
            name = relation.get('name')
            if name in seen: continue
            seen.add(name)
            tables.append({'name':name, 'table_identifier':relation.get('table'),
                           'columns':[{'name':c.get('name'),'datatype':c.get('datatype'), 'ordinal':c.get('ordinal')} for c in relation.findall('./columns/column')],
                           'source_xpath':trace(relation)})
        calculations = []
        for c in ds.findall('./column'):
            calc = c.find('calculation')
            if calc is None: continue
            calculations.append({'name':c.get('name'),'caption':c.get('caption'), 'calculation_class':calc.get('class'),
                                 'formula':calc.get('formula'), 'column':calc.get('column'),
                                 'bins':[{'value':b.get('value'), 'members':[(v.text or '').strip() for v in b.findall('value')]} for b in calc.findall('bin')],
                                 'source_xpath':trace(c)})
        conns = []
        for c in ds.findall('.//named-connection/connection'):
            conns.append({'class':c.get('class'),'directory':c.get('directory'),'filename':c.get('filename'),
                          'source_xpath':trace(c)})
        rels = []
        for rel in ds.findall('./object-graph/relationships/relationship'):
            exp=rel.find('expression')
            rels.append({'operator': exp.get('op') if exp is not None else None,
                         'left_field':exp[0].get('op') if exp is not None and len(exp)>0 else None,
                         'right_field':exp[1].get('op') if exp is not None and len(exp)>1 else None,
                         'left_object':rel.find('first-end-point').get('object-id') if rel.find('first-end-point') is not None else None,
                         'right_object':rel.find('second-end-point').get('object-id') if rel.find('second-end-point') is not None else None,
                         'source_xpath':trace(rel)})
        data_sources.append({'id':ds.get('name'), 'name':ds.get('caption') or ds.get('name'),
                             'connections':conns,'tables':tables,'calculated_fields':calculations,
                             'relationships':rels, 'source_xpath':trace(ds)})

    worksheets=[]
    for w in root.findall('./worksheets/worksheet'):
        pane_infos=[]
        for p in w.findall('./table/panes/pane'):
            mark=p.find('mark')
            pane_infos.append({'id':p.get('id'), 'mark_class':mark.get('class') if mark is not None else None,
                               'encodings':[{'channel':x.tag,'column':x.get('column')} for x in p.findall('./encodings/*')],
                               'style':formats(p), 'source_xpath':trace(p)})
        col_instances=[]
        for ci in w.findall('.//column-instance'):
            col_instances.append({'column':ci.get('column'), 'derivation':ci.get('derivation'),
                                  'name':ci.get('name'),'type':ci.get('type')})
        worksheets.append({'name':w.get('name'), 'rows':w.findtext('./table/rows') or '',
                           'cols':w.findtext('./table/cols') or '',
                           'panes':pane_infos,
                           'filters':[{'column':f.get('column'), 'class':f.get('class'),
                                       'groupfilters':[dict(g.attrib) for g in f.findall('.//groupfilter')],
                                       'source_xpath':trace(f)} for f in w.findall('.//filter')],
                           'column_instances':col_instances,
                           'datasource_ids':[x.get('datasource') for x in w.findall('.//datasource-dependencies')],
                           'source_xpath':trace(w)})

    dashboards=[]
    for d in root.findall('./dashboards/dashboard'):
        size=d.find('size')
        width=int(size.get('maxwidth')) if size is not None and size.get('maxwidth') else None
        height=int(size.get('maxheight')) if size is not None and size.get('maxheight') else None
        zones=[zone(z) for z in d.findall('./zones/zone')]
        def enrich(z):
            if width and height:
                z['layout_pixels']={k:round(v * (width if k in ('x','w') else height),2) for k,v in z['layout_fraction'].items()}
            for child in z['children']: enrich(child)
        for z in zones: enrich(z)
        dashboards.append({'name':d.get('name'), 'size':dict(size.attrib) if size is not None else None,
                           'width_px':width,'height_px':height,'zones':zones,'source_xpath':trace(d)})

    actions=[]
    for a in root.findall('./actions/action'):
        source=a.find('source'); activation=a.find('activation')
        actions.append({'name':a.get('name'),'caption':a.get('caption'),
                        'source_worksheet':source.get('worksheet') if source is not None else None,
                        'source_dashboard':source.get('dashboard') if source is not None else None,
                        'trigger':activation.get('type') if activation is not None else None,
                        'auto_clear':activation.get('auto-clear') if activation is not None else None,
                        'source_xpath':trace(a)})

    has_custom_sql = bool(root.xpath('.//relation[@type="text"]'))
    return {'source_file':path.name,
            'workbook_metadata':{'version':root.get('version'),'source_build':root.get('source-build'),
                                 'source_platform':root.get('source-platform')},
            'counts':{'dashboards':len(dashboards),'worksheets':len(worksheets),
                      'dashboard_zones':sum(len(d.findall('.//zone')) for d in root.findall('./dashboards/dashboard')),
                      'actions':len(actions)},
            'dashboards':dashboards,'worksheets':worksheets,'data_sources':data_sources,
            'parameters':params,'actions':actions,
            'notes':['This file is a workbook definition, not the referenced CSV content.',
                     'Automatic marks do not prove a specific chart type. Review Tableau pane/layout configuration.',
                     'Tableau-generated geography and relationship semantics need explicit migration validation.',
                     ('Some custom SQL relations exist; inspect those separately.' if has_custom_sql else 'No explicit custom SQL relation found; runtime SQL must be reconstructed from metadata.')]}

if __name__ == '__main__':
    ap=argparse.ArgumentParser()
    ap.add_argument('twb',type=Path)
    ap.add_argument('-o','--output',type=Path,default=Path('twb_inventory.json'))
    args=ap.parse_args()
    args.output.write_text(json.dumps(inspect_twb(args.twb),indent=2,ensure_ascii=False),encoding='utf-8')
    print('Wrote',args.output)
