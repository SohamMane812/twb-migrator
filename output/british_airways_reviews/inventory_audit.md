# Inventory vs TWB XML audit

Summary: gap=27, match=82, note=11

## Gap (27)

| Area | Subject | Detail | XML evidence |
|---|---|---|---|
| zone | zone 1 style | inventory style=[] but XML <zone-style> has {'border-color': '#000000', 'border-style': 'none', 'border-width': '0', 'background-color': '#013220'} | `/workbook/dashboards/dashboard/zones/zone[1]` |
| zone | zone 1 text formatting | run formatting not in inventory: [{'bold': 'true', 'fontalignment': '1', 'fontcolor': '#ffffff', 'fontsize': '18'}] | `/workbook/dashboards/dashboard/zones/zone[1]/formatted-text` |
| zone | zone 9 style | inventory style=[] but XML <zone-style> has {'border-color': '#000000', 'border-style': 'none', 'border-width': '0', 'margin': '4'} | `/workbook/dashboards/dashboard/zones/zone[5]/zone[1]` |
| zone | zone 5 style | inventory style=[] but XML <zone-style> has {'border-color': '#000000', 'border-style': 'none', 'border-width': '0', 'margin': '4'} | `/workbook/dashboards/dashboard/zones/zone[5]/zone[2]` |
| zone | zone 5 filter definition | control bound to shared:federated.1pcnwoo1g4pvph10ksfk00hadk1e:5 (shared-view filter) - inventory has no link | `/workbook/dashboards/dashboard/zones/zone[5]/zone[2]` |
| zone | zone 7 style | inventory style=[] but XML <zone-style> has {'border-color': '#000000', 'border-style': 'none', 'border-width': '0', 'margin': '4'} | `/workbook/dashboards/dashboard/zones/zone[5]/zone[3]` |
| zone | zone 7 filter definition | control bound to shared:federated.1pcnwoo1g4pvph10ksfk00hadk1e:3 (shared-view filter) - inventory has no link | `/workbook/dashboards/dashboard/zones/zone[5]/zone[3]` |
| zone | zone 6 style | inventory style=[] but XML <zone-style> has {'border-color': '#000000', 'border-style': 'none', 'border-width': '0', 'margin': '4'} | `/workbook/dashboards/dashboard/zones/zone[5]/zone[4]` |
| zone | zone 6 filter definition | control bound to shared:federated.1pcnwoo1g4pvph10ksfk00hadk1e:4 (shared-view filter) - inventory has no link | `/workbook/dashboards/dashboard/zones/zone[5]/zone[4]` |
| zone | zone 8 style | inventory style=[] but XML <zone-style> has {'border-color': '#000000', 'border-style': 'none', 'border-width': '0', 'margin': '4'} | `/workbook/dashboards/dashboard/zones/zone[5]/zone[5]` |
| zone | zone 8 filter definition | control bound to shared:federated.1pcnwoo1g4pvph10ksfk00hadk1e:1 (shared-view filter) - inventory has no link | `/workbook/dashboards/dashboard/zones/zone[5]/zone[5]` |
| zone | zone 13 style | inventory style=[] but XML <zone-style> has {'border-color': '#000000', 'border-style': 'none', 'border-width': '0', 'margin': '4'} | `/workbook/dashboards/dashboard/zones/zone[5]/zone[6]` |
| zone | zone 13 filter definition | control bound to shared:federated.1pcnwoo1g4pvph10ksfk00hadk1e:2 (shared-view filter) - inventory has no link | `/workbook/dashboards/dashboard/zones/zone[5]/zone[6]` |
| zone | zone 12 style | inventory style=[] but XML <zone-style> has {'border-color': '#000000', 'border-style': 'none', 'border-width': '0', 'background-color': '#013220'} | `/workbook/dashboards/dashboard/zones/zone[7]` |
| worksheet | Aircraft | not in inventory: title 'Average <[Parameters].[Parameter 1]> By Aircraft'; 1 sort(s); 7 slice fields; 17 worksheet style formats + 2 style encodings (palettes/map extents); pane-to-axis binding (x-axis-name) | `/workbook/worksheets/worksheet[1]` |
| worksheet | Map | not in inventory: title 'Average <[Parameters].[Parameter 1]> By Country'; customized tooltip; 7 slice fields; 56 worksheet style formats + 3 style encodings (palettes/map extents) | `/workbook/worksheets/worksheet[2]` |
| worksheet | Month | not in inventory: title 'Average <[Parameters].[Parameter 1]> By Month'; 7 slice fields; 14 worksheet style formats + 0 style encodings (palettes/map extents) | `/workbook/worksheets/worksheet[3]` |
| worksheet | summary | not in inventory: customized label; 1 sort(s); 9 slice fields; 9 worksheet style formats + 0 style encodings (palettes/map extents) | `/workbook/worksheets/worksheet[4]` |
| datasource | federated.1pcnwoo1g4pvph10ksfk00hadk1e field metadata | captions/roles/semantic roles for 24 fields not in inventory | `/workbook/datasources/datasource[2]` |
| datasource | federated.1pcnwoo1g4pvph10ksfk00hadk1e extract | extract enabled=True (Data/TableauTemp/#TableauTemp_1obrqgr0ofssh219cacss034t82p.hyper) not in inventory | `/workbook/datasources/datasource[2]/extract` |
| datasource | federated.1pcnwoo1g4pvph10ksfk00hadk1e action groups | ['[Action (Aircraft (group))]', '[Action (MONTH(Date))]', '[Action (Place)]'] (hidden fields that carry action filters) not in inventory | `/workbook/datasources/datasource[2]` |
| filters | shared-view filters | 5 datasource-scoped filters behind the sidebar controls are not in the inventory: ['Aircraft (group)', 'none:Continent:nk', 'none:seat_type:nk', 'none:traveller_type:nk', 'tmn:date:qk'] | `/workbook/shared-views/shared-view/filter[1]` |
| filters | tmn:date:qk saved range | {'min': '#2016-03-01 00:00:00#', 'max': '#2023-10-01 00:00:00#', 'included_values': 'in-range'} | `/workbook/shared-views/shared-view/filter[5]` |
| action | Filter 1 (generated) targets | command=tsc:tsl-filter, target=Dashboard 1, field_mapping=all; effective targets [('Aircraft', '[tmn:date:ok]'), ('Map', '[tmn:date:ok]'), ('summary', '[tmn:date:ok]')] not in inventory | `/workbook/actions/action[1]` |
| action | Filter 2 (generated) targets | command=tsc:tsl-filter, target=Dashboard 1, field_mapping=all; effective targets [('Aircraft', '[place]'), ('Month', '[place]'), ('summary', '[place]')] not in inventory | `/workbook/actions/action[2]` |
| action | Filter 3 (generated) targets | command=tsc:tsl-filter, target=Dashboard 1, field_mapping=all; effective targets [('Map', '[Aircraft (group)]'), ('Month', '[Aircraft (group)]'), ('summary', '[Aircraft (group)]')] not in inventory | `/workbook/actions/action[3]` |
| datagraph | Aircraft axis_title | avg:Calculation_467529988195790848:qk is bound to [Parameters].[Parameter 1] (not in inventory) | `/workbook/datagraph/graph/nodes/_.fcp.DatagraphNodeAxisTitle.true...axis-title-node` |

## Note (11)

| Area | Subject | Detail | XML evidence |
|---|---|---|---|
| zone | zone 1 role | inventory kind 'text' is not a visualization card; IR role=text, category=decoration | `/workbook/dashboards/dashboard/zones/zone[1]` |
| zone | zone 10 role | inventory kind 'layout-flow' is not a visualization card; IR role=container, category=layout | `/workbook/dashboards/dashboard/zones/zone[5]` |
| zone | zone 9 role | inventory kind 'paramctrl' is not a visualization card; IR role=parameter_control, category=control | `/workbook/dashboards/dashboard/zones/zone[5]/zone[1]` |
| zone | zone 5 role | inventory kind 'filter' is not a visualization card; IR role=filter_control, category=control | `/workbook/dashboards/dashboard/zones/zone[5]/zone[2]` |
| zone | zone 7 role | inventory kind 'filter' is not a visualization card; IR role=filter_control, category=control | `/workbook/dashboards/dashboard/zones/zone[5]/zone[3]` |
| zone | zone 6 role | inventory kind 'filter' is not a visualization card; IR role=filter_control, category=control | `/workbook/dashboards/dashboard/zones/zone[5]/zone[4]` |
| zone | zone 8 role | inventory kind 'filter' is not a visualization card; IR role=filter_control, category=control | `/workbook/dashboards/dashboard/zones/zone[5]/zone[5]` |
| zone | zone 13 role | inventory kind 'filter' is not a visualization card; IR role=filter_control, category=control | `/workbook/dashboards/dashboard/zones/zone[5]/zone[6]` |
| zone | zone 12 role | inventory kind 'empty' is not a visualization card; IR role=spacer, category=layout | `/workbook/dashboards/dashboard/zones/zone[7]` |
| parameter | Pick a metric | inventory lists the parameter as a calculated field too; IR models it once as a Parameter | `/workbook/datasources/datasource[1]/column` |
| datasource | Countries.csv location | inventory connections list only ['ba_reviews.csv']; Countries.csv shares the same named connection, so its declared location is D:/Projects/British Airways Review Dashboard/Countries.csv | `/workbook/datasources/datasource[2]/connection/relation/relation[2]` |

## Match (82)

| Area | Subject | Detail | XML evidence |
|---|---|---|---|
| traceability | inventory source_xpath values | all resolve to exactly one XML element | `` |
| workbook | version | '18.1' | `` |
| workbook | source_build | '2024.3.0 (20243.24.1010.1014)' | `` |
| counts | dashboards | 1 | `` |
| counts | worksheets | 4 | `` |
| counts | dashboard_zones | 13 | `` |
| counts | actions | 3 | `` |
| dashboard | Dashboard 1 size | (1200, 700) | `/workbook/dashboards/dashboard` |
| dashboard | Dashboard 1 zone ids | ['1', '10', '11', '12', '13', '2', '3', '4', '5', '6', '7', '8', '9'] | `/workbook/dashboards/dashboard` |
| zone | zone 1 kind | 'text' | `/workbook/dashboards/dashboard/zones/zone[1]` |
| zone | zone 1 xpath | '/workbook/dashboards/dashboard/zones/zone[1]' | `/workbook/dashboards/dashboard/zones/zone[1]` |
| zone | zone 1 raw geometry | {'x': 0.0, 'y': 0.0, 'w': 16667.0, 'h': 14286.0} | `/workbook/dashboards/dashboard/zones/zone[1]` |
| zone | zone 1 text | 'British Airways Reviews' | `/workbook/dashboards/dashboard/zones/zone[1]/formatted-text` |
| zone | zone 2 kind | 'worksheet' | `/workbook/dashboards/dashboard/zones/zone[2]` |
| zone | zone 2 xpath | '/workbook/dashboards/dashboard/zones/zone[2]' | `/workbook/dashboards/dashboard/zones/zone[2]` |
| zone | zone 2 raw geometry | {'x': 16667.0, 'y': 0.0, 'w': 83250.0, 'h': 14286.0} | `/workbook/dashboards/dashboard/zones/zone[2]` |
| zone | zone 3 kind | 'worksheet' | `/workbook/dashboards/dashboard/zones/zone[3]` |
| zone | zone 3 xpath | '/workbook/dashboards/dashboard/zones/zone[3]' | `/workbook/dashboards/dashboard/zones/zone[3]` |
| zone | zone 3 raw geometry | {'x': 18333.0, 'y': 15714.0, 'w': 37000.0, 'h': 40000.0} | `/workbook/dashboards/dashboard/zones/zone[3]` |
| zone | zone 4 kind | 'worksheet' | `/workbook/dashboards/dashboard/zones/zone[4]` |
| zone | zone 4 xpath | '/workbook/dashboards/dashboard/zones/zone[4]' | `/workbook/dashboards/dashboard/zones/zone[4]` |
| zone | zone 4 raw geometry | {'x': 56250.0, 'y': 15714.0, 'w': 43083.0, 'h': 40000.0} | `/workbook/dashboards/dashboard/zones/zone[4]` |
| zone | zone 10 kind | 'layout-flow' | `/workbook/dashboards/dashboard/zones/zone[5]` |
| zone | zone 10 xpath | '/workbook/dashboards/dashboard/zones/zone[5]' | `/workbook/dashboards/dashboard/zones/zone[5]` |
| zone | zone 10 raw geometry | {'x': 0.0, 'y': 14571.0, 'w': 16667.0, 'h': 85000.0} | `/workbook/dashboards/dashboard/zones/zone[5]` |
| zone | zone 9 kind | 'paramctrl' | `/workbook/dashboards/dashboard/zones/zone[5]/zone[1]` |
| zone | zone 9 xpath | '/workbook/dashboards/dashboard/zones/zone[5]/zone[1]' | `/workbook/dashboards/dashboard/zones/zone[5]/zone[1]` |
| zone | zone 9 raw geometry | {'x': 0.0, 'y': 14571.0, 'w': 16667.0, 'h': 19047.0} | `/workbook/dashboards/dashboard/zones/zone[5]/zone[1]` |
| zone | zone 5 kind | 'filter' | `/workbook/dashboards/dashboard/zones/zone[5]/zone[2]` |
| zone | zone 5 xpath | '/workbook/dashboards/dashboard/zones/zone[5]/zone[2]' | `/workbook/dashboards/dashboard/zones/zone[5]/zone[2]` |
| zone | zone 5 raw geometry | {'x': 0.0, 'y': 33618.0, 'w': 16667.0, 'h': 10429.0} | `/workbook/dashboards/dashboard/zones/zone[5]/zone[2]` |
| zone | zone 7 kind | 'filter' | `/workbook/dashboards/dashboard/zones/zone[5]/zone[3]` |
| zone | zone 7 xpath | '/workbook/dashboards/dashboard/zones/zone[5]/zone[3]' | `/workbook/dashboards/dashboard/zones/zone[5]/zone[3]` |
| zone | zone 7 raw geometry | {'x': 0.0, 'y': 44047.0, 'w': 16667.0, 'h': 19047.0} | `/workbook/dashboards/dashboard/zones/zone[5]/zone[3]` |
| zone | zone 6 kind | 'filter' | `/workbook/dashboards/dashboard/zones/zone[5]/zone[4]` |
| zone | zone 6 xpath | '/workbook/dashboards/dashboard/zones/zone[5]/zone[4]' | `/workbook/dashboards/dashboard/zones/zone[5]/zone[4]` |
| zone | zone 6 raw geometry | {'x': 0.0, 'y': 63094.0, 'w': 16667.0, 'h': 19047.0} | `/workbook/dashboards/dashboard/zones/zone[5]/zone[4]` |
| zone | zone 8 kind | 'filter' | `/workbook/dashboards/dashboard/zones/zone[5]/zone[5]` |
| zone | zone 8 xpath | '/workbook/dashboards/dashboard/zones/zone[5]/zone[5]' | `/workbook/dashboards/dashboard/zones/zone[5]/zone[5]` |
| zone | zone 8 raw geometry | {'x': 0.0, 'y': 82141.0, 'w': 16667.0, 'h': 8714.0} | `/workbook/dashboards/dashboard/zones/zone[5]/zone[5]` |
| zone | zone 13 kind | 'filter' | `/workbook/dashboards/dashboard/zones/zone[5]/zone[6]` |
| zone | zone 13 xpath | '/workbook/dashboards/dashboard/zones/zone[5]/zone[6]' | `/workbook/dashboards/dashboard/zones/zone[5]/zone[6]` |
| zone | zone 13 raw geometry | {'x': 0.0, 'y': 90855.0, 'w': 16667.0, 'h': 8716.0} | `/workbook/dashboards/dashboard/zones/zone[5]/zone[6]` |
| zone | zone 11 kind | 'worksheet' | `/workbook/dashboards/dashboard/zones/zone[6]` |
| zone | zone 11 xpath | '/workbook/dashboards/dashboard/zones/zone[6]' | `/workbook/dashboards/dashboard/zones/zone[6]` |
| zone | zone 11 raw geometry | {'x': 18333.0, 'y': 56429.0, 'w': 80917.0, 'h': 42857.0} | `/workbook/dashboards/dashboard/zones/zone[6]` |
| zone | zone 12 kind | 'empty' | `/workbook/dashboards/dashboard/zones/zone[7]` |
| zone | zone 12 xpath | '/workbook/dashboards/dashboard/zones/zone[7]' | `/workbook/dashboards/dashboard/zones/zone[7]` |
| zone | zone 12 raw geometry | {'x': 16667.0, 'y': 14286.0, 'w': 250.0, 'h': 85714.0} | `/workbook/dashboards/dashboard/zones/zone[7]` |
| worksheet | Aircraft rows | '[federated.1pcnwoo1g4pvph10ksfk00hadk1e].[Aircraft (group)]' | `/workbook/worksheets/worksheet[1]` |
| worksheet | Aircraft cols | '([federated.1pcnwoo1g4pvph10ksfk00hadk1e].[avg:Calculation_467529988195790848:qk] + [federated.1pcnwoo1g4pvph10ksfk00hadk1e].[__tableau_internal_object_id__].[cnt:ba_reviews.csv_693B5AD7C0CC43C9AB5E245D8FB67E5F:qk])' | `/workbook/worksheets/worksheet[1]` |
| worksheet | Aircraft pane marks | ['Automatic', 'Automatic', 'Automatic'] | `/workbook/worksheets/worksheet[1]` |
| worksheet | Aircraft encodings | [[], [('color', '[federated.1pcnwoo1g4pvph10ksfk00hadk1e].[avg:Calculation_467529988195790848:qk]')], [('color', '[federated.1pcnwoo1g4pvph10ksfk00hadk1e].[__tableau_internal_object_id__].[cnt:ba_reviews.csv_693B5AD7C0CC43C9AB5E245D8FB67E5F:qk]')]] | `/workbook/worksheets/worksheet[1]` |
| worksheet | Aircraft filter columns | ['[federated.1pcnwoo1g4pvph10ksfk00hadk1e].[Action (MONTH(Date))]', '[federated.1pcnwoo1g4pvph10ksfk00hadk1e].[Action (Place)]'] | `/workbook/worksheets/worksheet[1]` |
| worksheet | Map rows | '[federated.1pcnwoo1g4pvph10ksfk00hadk1e].[Latitude (generated)]' | `/workbook/worksheets/worksheet[2]` |
| worksheet | Map cols | '[federated.1pcnwoo1g4pvph10ksfk00hadk1e].[Longitude (generated)]' | `/workbook/worksheets/worksheet[2]` |
| worksheet | Map pane marks | ['Automatic'] | `/workbook/worksheets/worksheet[2]` |
| worksheet | Map encodings | [[('color', '[federated.1pcnwoo1g4pvph10ksfk00hadk1e].[avg:Calculation_467529988195790848:qk]'), ('lod', '[federated.1pcnwoo1g4pvph10ksfk00hadk1e].[none:place:nk]'), ('tooltip', '[federated.1pcnwoo1g4pvph10ksfk00hadk1e].[__tableau_internal_object_id__].[cnt:ba_reviews.csv_693B5AD7C0CC43C9AB5E245D8FB… | `/workbook/worksheets/worksheet[2]` |
| worksheet | Map filter columns | ['[federated.1pcnwoo1g4pvph10ksfk00hadk1e].[Action (Aircraft (group))]', '[federated.1pcnwoo1g4pvph10ksfk00hadk1e].[Action (MONTH(Date))]'] | `/workbook/worksheets/worksheet[2]` |
| worksheet | Month rows | '[federated.1pcnwoo1g4pvph10ksfk00hadk1e].[avg:Calculation_467529988195790848:qk]' | `/workbook/worksheets/worksheet[3]` |
| worksheet | Month cols | '[federated.1pcnwoo1g4pvph10ksfk00hadk1e].[tmn:date:qk]' | `/workbook/worksheets/worksheet[3]` |
| worksheet | Month pane marks | ['Automatic'] | `/workbook/worksheets/worksheet[3]` |
| worksheet | Month encodings | [[]] | `/workbook/worksheets/worksheet[3]` |
| worksheet | Month filter columns | ['[federated.1pcnwoo1g4pvph10ksfk00hadk1e].[Action (Aircraft (group))]', '[federated.1pcnwoo1g4pvph10ksfk00hadk1e].[Action (Place)]'] | `/workbook/worksheets/worksheet[3]` |
| worksheet | summary rows | '' | `/workbook/worksheets/worksheet[4]` |
| worksheet | summary cols | '[federated.1pcnwoo1g4pvph10ksfk00hadk1e].[:Measure Names]' | `/workbook/worksheets/worksheet[4]` |
| worksheet | summary pane marks | ['Automatic'] | `/workbook/worksheets/worksheet[4]` |
| worksheet | summary encodings | [[('text', '[federated.1pcnwoo1g4pvph10ksfk00hadk1e].[Multiple Values]'), ('text', '[federated.1pcnwoo1g4pvph10ksfk00hadk1e].[:Measure Names]')]] | `/workbook/worksheets/worksheet[4]` |
| worksheet | summary filter columns | ['[federated.1pcnwoo1g4pvph10ksfk00hadk1e].[:Measure Names]', '[federated.1pcnwoo1g4pvph10ksfk00hadk1e].[Action (Aircraft (group))]', '[federated.1pcnwoo1g4pvph10ksfk00hadk1e].[Action (MONTH(Date))]', '[federated.1pcnwoo1g4pvph10ksfk00hadk1e].[Action (Place)]'] | `/workbook/worksheets/worksheet[4]` |
| datasource | Parameters tables | [] | `` |
| datasource | federated.1pcnwoo1g4pvph10ksfk00hadk1e tables | ['Countries.csv', 'ba_reviews.csv'] | `` |
| table | ba_reviews.csv columns | [('header', 'string', 0), ('author', 'string', 1), ('date', 'date', 2), ('place', 'string', 3), ('content', 'string', 4), ('aircraft', 'string', 5), ('traveller_type', 'string', 6), ('seat_type', 'string', 7), ('route', 'string', 8), ('date_flown', 'date', 9), ('recommended', 'string', 10), ('trip_v… | `/workbook/datasources/datasource[2]/connection/relation/relation[1]` |
| table | Countries.csv columns | [('Country', 'string', 0), ('Code', 'string', 1), ('Continent', 'string', 2), ('Region', 'string', 3)] | `/workbook/datasources/datasource[2]/connection/relation/relation[2]` |
| calculation | [Aircraft (group)] formula | None | `/workbook/datasources/datasource[2]/column[1]` |
| calculation | [Aircraft (group)] bin 'Various' members (exact code points, n=140) | ['777', '777-300 and A320', '787', 'A19', 'A219', 'A230', 'A318', 'A319 / A380 / Boeing 737', 'A319 / Boeing 747', 'A319 / Boeing 747-400', 'A319 / Boeing 777', 'A319 / Boeing 787-8', 'A319 / Boeing 787-9', 'A319 / Boeing 789', 'A319 / Boeing777', 'A319/320', 'A319/A320', 'A320 / Boeing 747-400', 'A… | `/workbook/datasources/datasource[2]/column[1]` |
| calculation | Selected Metric formula | "CASE [Parameters].[Parameter 1]\nwhen 'Overall Rating' then [rating]\nwhen 'Cabin Staff Service' then [cabin_staff_service]\nwhen 'Entertainment' then [entertainment]\nwhen 'Food' then [food_beverages]\nwhen 'Ground Service' then [ground_service]\nwhen 'Seat Comfort' then [seat_comfort]\nwhen 'Valu… | `/workbook/datasources/datasource[2]/column[2]` |
| relationship | [place]=[Country] | '[place]' | `/workbook/datasources/datasource[2]/object-graph/relationships/relationship` |
| parameter | Pick a metric values | ['Overall Rating', 'Cabin Staff Service', 'Entertainment', 'Food', 'Ground Service', 'Seat Comfort', 'Value'] | `/workbook/datasources/datasource[1]/column` |
| parameter | Pick a metric default | 'Overall Rating' | `/workbook/datasources/datasource[1]/column` |
| action | Filter 1 (generated) source/trigger | ('Month', 'on-select', 'true') | `/workbook/actions/action[1]` |
| action | Filter 2 (generated) source/trigger | ('Map', 'on-select', 'true') | `/workbook/actions/action[2]` |
| action | Filter 3 (generated) source/trigger | ('Aircraft', 'on-select', 'true') | `/workbook/actions/action[3]` |
