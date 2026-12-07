# Phase 3 query report

Workbook: `SYNTHETIC_sales_semantics.twb`  (sha256 `31023591b03b…`)

## Confidence levels per worksheet

| Worksheet | Query id | Status | Metadata | SQL generated | Syntax | Schema-bound | Executed | Matches Tableau |
|---|---|---|---|---|---|---|---|---|
| ByRegion | `q_11111111-0000-0000-0000-000000000001` | **blocked_missing_data** | yes | yes | yes | yes | no | no |
| ByMonth | `q_11111111-0000-0000-0000-000000000002` | **blocked_missing_data** | yes | yes | yes | yes | no | no |
| Kpis | `q_11111111-0000-0000-0000-000000000003` | **blocked_missing_data** | yes | yes | yes | yes | no | no |
| ByZone | `q_11111111-0000-0000-0000-000000000004` | **blocked_missing_data** | yes | yes | yes | yes | no | no |
| ByGroup | `q_11111111-0000-0000-0000-000000000005` | **blocked_missing_data** | yes | yes | yes | yes | no | no |
| Ranked | `q_11111111-0000-0000-0000-000000000006` | **unsupported** | yes | no | no | no | no | no |

## Blockers and unsupported semantics

**ByRegion**
- source data not supplied: ['orders.csv', 'regions.csv']
- no Tableau output (rendered values or extract) is available to compare results against

**ByMonth**
- source data not supplied: ['orders.csv', 'regions.csv']
- no Tableau output (rendered values or extract) is available to compare results against

**Kpis**
- source data not supplied: ['orders.csv', 'regions.csv']
- no Tableau output (rendered values or extract) is available to compare results against

**ByZone**
- source data not supplied: ['orders.csv', 'regions.csv']
- no Tableau output (rendered values or extract) is available to compare results against

**ByGroup**
- source data not supplied: ['orders.csv', 'regions.csv']
- no Tableau output (rendered values or extract) is available to compare results against

**Ranked**
- unsupported: calculation 'Sales Rank' cannot be translated: table calculation RANK() depends on Tableau partitioning/addressing

## Diagnostics

| Severity | Code | Subject | Message |
|---|---|---|---|
| blocker | SOURCE_DATA_MISSING | table:orders.csv | orders.csv is not in the workbook (declared at C:/synthetic/orders.csv); queries cannot execute until it is supplied with --data-dir. |
| blocker | SOURCE_DATA_MISSING | table:regions.csv | regions.csv is not in the workbook (declared at C:/synthetic/regions.csv); queries cannot execute until it is supplied with --data-dir. |
| error | UNSUPPORTED_SEMANTICS | worksheet:Ranked | calculation 'Sales Rank' cannot be translated: table calculation RANK() depends on Tableau partitioning/addressing |
| warning | COLLATION_SEMANTICS_UNVERIFIED | field:[federated.syn5].[Region] | Region is compared exactly (case- and whitespace-sensitive) in ['relationship [region]=[Region]']. Tableau's collation {'flag': '0', 'name': 'LEN_RGB'} is not documented; if it is case-insensitive, Tableau could match more values. |
| warning | COLLATION_SEMANTICS_UNVERIFIED | field:[federated.syn5].[Zone] | Zone is compared exactly (case- and whitespace-sensitive) in ['filter Zone']. Tableau's collation {'flag': '0', 'name': 'LEN_RGB'} is not documented; if it is case-insensitive, Tableau could match more values. |
| warning | COLLATION_SEMANTICS_UNVERIFIED | field:[federated.syn5].[product] | Product is compared exactly (case- and whitespace-sensitive) in ['group Product (group)']. Tableau's collation {'flag': '0', 'name': 'LEN_RGB'} is not documented; if it is case-insensitive, Tableau could match more values. |
| warning | COLLATION_SEMANTICS_UNVERIFIED | field:[federated.syn5].[region] | Region is compared exactly (case- and whitespace-sensitive) in ['action Region', 'relationship [region]=[Region]']. Tableau's collation {'flag': '0', 'name': 'LEN_RGB'} is not documented; if it is case-insensitive, Tableau could match more  |
| warning | COLLATION_SEMANTICS_UNVERIFIED | field:[federated.syn5].[segment] | Segment is compared exactly (case- and whitespace-sensitive) in ['filter Segment']. Tableau's collation {'flag': '0', 'name': 'LEN_RGB'} is not documented; if it is case-insensitive, Tableau could match more values. |
| warning | RELATIONSHIP_CARDINALITY_UNDECLARED | relationship:orders.csv.[region]=regions.csv.[Region] | No unique-key / guaranteed-value options are declared, so neither key uniqueness nor referential integrity is known. Check with the data: is the related key unique, and do all base keys match? |
| warning | RELATIONSHIP_FILTER_UNVERIFIED | worksheet:ByGroup | Filter on regions_csv reaches orders_csv through relationship [region]=[Region] (semi-join). Key matching is exact; base rows without a match are excluded only while the filter is restricted. |
| warning | RELATIONSHIP_FILTER_UNVERIFIED | worksheet:ByMonth | Filter on regions_csv reaches orders_csv through relationship [region]=[Region] (semi-join). Key matching is exact; base rows without a match are excluded only while the filter is restricted. |
| warning | RELATIONSHIP_FILTER_UNVERIFIED | worksheet:ByRegion | Filter on regions_csv reaches orders_csv through relationship [region]=[Region] (semi-join). Key matching is exact; base rows without a match are excluded only while the filter is restricted. |
| warning | RELATIONSHIP_FILTER_UNVERIFIED | worksheet:Kpis | Filter on regions_csv reaches orders_csv through relationship [region]=[Region] (semi-join). Key matching is exact; base rows without a match are excluded only while the filter is restricted. |
| warning | RELATIONSHIP_JOIN_UNVERIFIED | worksheet:ByZone | LEFT JOIN regions_csv through relationship [region]=[Region]: exact only if the related key is unique, which needs the data. |
| warning | TEXT_FILE_LOCALE | table:orders.csv | Tableau reads orders.csv with locale 'en_US'; dates must be parsed the same way when the file is loaded (use --date-format if auto-detection differs). |
| warning | TEXT_FILE_LOCALE | table:regions.csv | Tableau reads regions.csv with locale 'en_US'; dates must be parsed the same way when the file is loaded (use --date-format if auto-detection differs). |
| warning | UNUSUAL_WHITESPACE | bin:[Product (group)]:Widgets | Member 'Widget\xa0B' contains NO-BREAK SPACE; match exactly. |
| info | CUSTOM_SQL_NONE | workbook | No custom SQL relations in any datasource; every query is reconstructed from worksheet and datasource metadata. Tableau's runtime SQL is not stored in a TWB. |
| info | DEFAULT_SORT_ASSUMED | worksheet:ByGroup | Dimensions ['product_group'] are ordered ascending with NULLs last; Tableau's exact default order (and NULL placement) is not verified. |
| info | DEFAULT_SORT_ASSUMED | worksheet:ByMonth | Dimensions ['tmn_order_date'] are ordered ascending with NULLs last; Tableau's exact default order (and NULL placement) is not verified. |
| info | DEFAULT_SORT_ASSUMED | worksheet:ByRegion | Dimensions ['none_region'] are ordered ascending with NULLs last; Tableau's exact default order (and NULL placement) is not verified. |
| info | DEFAULT_SORT_ASSUMED | worksheet:ByZone | Dimensions ['none_zone'] are ordered ascending with NULLs last; Tableau's exact default order (and NULL placement) is not verified. |
| info | MEASURE_NAMES_PIVOT | worksheet:Kpis | Measure Names/Values: 3 measures are returned as columns of one row per mark; measure_names gives their display order. |

## Card mapping

**Sales**
- card `22222222-0000-0000-0000-000000000001/10` → worksheet `Kpis` → `q_11111111-0000-0000-0000-000000000003`
- card `22222222-0000-0000-0000-000000000001/11` → worksheet `ByRegion` → `q_11111111-0000-0000-0000-000000000001`
- card `22222222-0000-0000-0000-000000000001/12` → worksheet `ByMonth` → `q_11111111-0000-0000-0000-000000000002`
- card `22222222-0000-0000-0000-000000000001/13` → worksheet `ByGroup` → `q_11111111-0000-0000-0000-000000000005`
- card `22222222-0000-0000-0000-000000000001/14` → worksheet `Ranked` → `q_11111111-0000-0000-0000-000000000006`
- control #20 (parameter_control) binds ['p_parameter_1'] → 1 queries
- control #21 (filter_control) binds ['f_none_segment_nk_all', 'f_none_segment_nk_values'] → 5 queries
- control #22 (filter_control) binds ['f_tmn_order_date_qk_all', 'f_tmn_order_date_qk_max', 'f_tmn_order_date_qk_min'] → 5 queries
- control #23 (filter_control) binds ['f_none_zone_nk_all', 'f_none_zone_nk_values'] → 5 queries
- action Filter by region from `ByRegion` binds ['a_actionregion_1_active', 'a_actionregion_1_values'] → 3 queries

## SQL (parameterized)

### ByRegion

```sql
SELECT
  "orders_csv"."region" AS "none_region",
  SUM("orders_csv"."sales") AS "sum_sales"
FROM "orders_csv"
WHERE
  (
    CAST($f_none_segment_nk_all AS BOOLEAN)
    OR ARRAY_CONTAINS(CAST($f_none_segment_nk_values AS TEXT[]), "orders_csv"."segment")
  )
  AND (
    CAST($f_tmn_order_date_qk_all AS BOOLEAN)
    OR (
      NOT CAST(DATE_TRUNC('MONTH', "orders_csv"."order_date") AS DATE) IS NULL
      AND (
        (
          CAST($f_tmn_order_date_qk_min AS DATE) IS NULL
          OR CAST(DATE_TRUNC('MONTH', "orders_csv"."order_date") AS DATE) >= CAST($f_tmn_order_date_qk_min AS DATE)
        )
        AND (
          CAST($f_tmn_order_date_qk_max AS DATE) IS NULL
          OR CAST(DATE_TRUNC('MONTH', "orders_csv"."order_date") AS DATE) <= CAST($f_tmn_order_date_qk_max AS DATE)
        )
      )
    )
  )
  AND (
    CAST($f_none_zone_nk_all AS BOOLEAN)
    OR "orders_csv"."region" IN (
      SELECT
        "regions_csv"."Region"
      FROM "regions_csv"
      WHERE
        ARRAY_CONTAINS(CAST($f_none_zone_nk_values AS TEXT[]), "regions_csv"."Zone")
    )
  )
  AND (
    CAST($f_product_group_all AS BOOLEAN)
    OR ARRAY_CONTAINS(
      CAST($f_product_group_values AS TEXT[]),
      (
        CASE
          WHEN "orders_csv"."product" IN ('Widget A', 'Widget B')
          THEN 'Widgets'
          WHEN "orders_csv"."product" IN ('Gadget')
          THEN 'Gadgets'
          ELSE "orders_csv"."product"
        END
      )
    )
  )
GROUP BY
  1
ORDER BY
  "sum_sales" DESC,
  "none_region" ASC
```

### ByMonth

```sql
SELECT
  CAST(DATE_TRUNC('MONTH', "orders_csv"."order_date") AS DATE) AS "tmn_order_date",
  AVG(
    (
      CASE CAST($p_parameter_1 AS TEXT)
        WHEN 'Sales'
        THEN "orders_csv"."sales"
        WHEN 'Quantity'
        THEN "orders_csv"."quantity"
      END
    )
  ) AS "avg_calculation_picked"
FROM "orders_csv"
WHERE
  (
    CAST($f_none_segment_nk_all AS BOOLEAN)
    OR ARRAY_CONTAINS(CAST($f_none_segment_nk_values AS TEXT[]), "orders_csv"."segment")
  )
  AND (
    CAST($f_tmn_order_date_qk_all AS BOOLEAN)
    OR (
      NOT CAST(DATE_TRUNC('MONTH', "orders_csv"."order_date") AS DATE) IS NULL
      AND (
        (
          CAST($f_tmn_order_date_qk_min AS DATE) IS NULL
          OR CAST(DATE_TRUNC('MONTH', "orders_csv"."order_date") AS DATE) >= CAST($f_tmn_order_date_qk_min AS DATE)
        )
        AND (
          CAST($f_tmn_order_date_qk_max AS DATE) IS NULL
          OR CAST(DATE_TRUNC('MONTH', "orders_csv"."order_date") AS DATE) <= CAST($f_tmn_order_date_qk_max AS DATE)
        )
      )
    )
  )
  AND (
    CAST($f_none_zone_nk_all AS BOOLEAN)
    OR "orders_csv"."region" IN (
      SELECT
        "regions_csv"."Region"
      FROM "regions_csv"
      WHERE
        ARRAY_CONTAINS(CAST($f_none_zone_nk_values AS TEXT[]), "regions_csv"."Zone")
    )
  )
  AND (
    CAST($f_product_group_all AS BOOLEAN)
    OR ARRAY_CONTAINS(
      CAST($f_product_group_values AS TEXT[]),
      (
        CASE
          WHEN "orders_csv"."product" IN ('Widget A', 'Widget B')
          THEN 'Widgets'
          WHEN "orders_csv"."product" IN ('Gadget')
          THEN 'Gadgets'
          ELSE "orders_csv"."product"
        END
      )
    )
  )
  AND (
    NOT CAST($a_actionregion_1_active AS BOOLEAN)
    OR ARRAY_CONTAINS(CAST($a_actionregion_1_values AS TEXT[]), "orders_csv"."region")
  )
GROUP BY
  1
ORDER BY
  "tmn_order_date" ASC
```

### Kpis

```sql
SELECT
  SUM("orders_csv"."sales") AS "sum_sales",
  COUNT(*) AS "cnt_orders_csv_aaa111",
  AVG("orders_csv"."quantity") AS "avg_quantity"
FROM "orders_csv"
WHERE
  (
    CAST($f_none_segment_nk_all AS BOOLEAN)
    OR ARRAY_CONTAINS(CAST($f_none_segment_nk_values AS TEXT[]), "orders_csv"."segment")
  )
  AND (
    CAST($f_tmn_order_date_qk_all AS BOOLEAN)
    OR (
      NOT CAST(DATE_TRUNC('MONTH', "orders_csv"."order_date") AS DATE) IS NULL
      AND (
        (
          CAST($f_tmn_order_date_qk_min AS DATE) IS NULL
          OR CAST(DATE_TRUNC('MONTH', "orders_csv"."order_date") AS DATE) >= CAST($f_tmn_order_date_qk_min AS DATE)
        )
        AND (
          CAST($f_tmn_order_date_qk_max AS DATE) IS NULL
          OR CAST(DATE_TRUNC('MONTH', "orders_csv"."order_date") AS DATE) <= CAST($f_tmn_order_date_qk_max AS DATE)
        )
      )
    )
  )
  AND (
    CAST($f_none_zone_nk_all AS BOOLEAN)
    OR "orders_csv"."region" IN (
      SELECT
        "regions_csv"."Region"
      FROM "regions_csv"
      WHERE
        ARRAY_CONTAINS(CAST($f_none_zone_nk_values AS TEXT[]), "regions_csv"."Zone")
    )
  )
  AND (
    CAST($f_product_group_all AS BOOLEAN)
    OR ARRAY_CONTAINS(
      CAST($f_product_group_values AS TEXT[]),
      (
        CASE
          WHEN "orders_csv"."product" IN ('Widget A', 'Widget B')
          THEN 'Widgets'
          WHEN "orders_csv"."product" IN ('Gadget')
          THEN 'Gadgets'
          ELSE "orders_csv"."product"
        END
      )
    )
  )
  AND (
    NOT CAST($a_actionregion_1_active AS BOOLEAN)
    OR ARRAY_CONTAINS(CAST($a_actionregion_1_values AS TEXT[]), "orders_csv"."region")
  )
```

### ByZone

```sql
SELECT
  "regions_csv"."Zone" AS "none_zone",
  SUM("orders_csv"."sales") AS "sum_sales"
FROM "orders_csv"
LEFT JOIN "regions_csv"
  ON "orders_csv"."region" = "regions_csv"."Region"
WHERE
  (
    CAST($f_none_segment_nk_all AS BOOLEAN)
    OR ARRAY_CONTAINS(CAST($f_none_segment_nk_values AS TEXT[]), "orders_csv"."segment")
  )
  AND (
    CAST($f_tmn_order_date_qk_all AS BOOLEAN)
    OR (
      NOT CAST(DATE_TRUNC('MONTH', "orders_csv"."order_date") AS DATE) IS NULL
      AND (
        (
          CAST($f_tmn_order_date_qk_min AS DATE) IS NULL
          OR CAST(DATE_TRUNC('MONTH', "orders_csv"."order_date") AS DATE) >= CAST($f_tmn_order_date_qk_min AS DATE)
        )
        AND (
          CAST($f_tmn_order_date_qk_max AS DATE) IS NULL
          OR CAST(DATE_TRUNC('MONTH', "orders_csv"."order_date") AS DATE) <= CAST($f_tmn_order_date_qk_max AS DATE)
        )
      )
    )
  )
  AND (
    CAST($f_none_zone_nk_all AS BOOLEAN)
    OR ARRAY_CONTAINS(CAST($f_none_zone_nk_values AS TEXT[]), "regions_csv"."Zone")
  )
  AND (
    CAST($f_product_group_all AS BOOLEAN)
    OR ARRAY_CONTAINS(
      CAST($f_product_group_values AS TEXT[]),
      (
        CASE
          WHEN "orders_csv"."product" IN ('Widget A', 'Widget B')
          THEN 'Widgets'
          WHEN "orders_csv"."product" IN ('Gadget')
          THEN 'Gadgets'
          ELSE "orders_csv"."product"
        END
      )
    )
  )
GROUP BY
  1
ORDER BY
  "none_zone" ASC
```

### ByGroup

```sql
SELECT
  (
    CASE
      WHEN "orders_csv"."product" IN ('Widget A', 'Widget B')
      THEN 'Widgets'
      WHEN "orders_csv"."product" IN ('Gadget')
      THEN 'Gadgets'
      ELSE "orders_csv"."product"
    END
  ) AS "product_group",
  COUNT(*) AS "cnt_orders_csv_aaa111"
FROM "orders_csv"
WHERE
  (
    CAST($f_none_segment_nk_all AS BOOLEAN)
    OR ARRAY_CONTAINS(CAST($f_none_segment_nk_values AS TEXT[]), "orders_csv"."segment")
  )
  AND (
    CAST($f_tmn_order_date_qk_all AS BOOLEAN)
    OR (
      NOT CAST(DATE_TRUNC('MONTH', "orders_csv"."order_date") AS DATE) IS NULL
      AND (
        (
          CAST($f_tmn_order_date_qk_min AS DATE) IS NULL
          OR CAST(DATE_TRUNC('MONTH', "orders_csv"."order_date") AS DATE) >= CAST($f_tmn_order_date_qk_min AS DATE)
        )
        AND (
          CAST($f_tmn_order_date_qk_max AS DATE) IS NULL
          OR CAST(DATE_TRUNC('MONTH', "orders_csv"."order_date") AS DATE) <= CAST($f_tmn_order_date_qk_max AS DATE)
        )
      )
    )
  )
  AND (
    CAST($f_none_zone_nk_all AS BOOLEAN)
    OR "orders_csv"."region" IN (
      SELECT
        "regions_csv"."Region"
      FROM "regions_csv"
      WHERE
        ARRAY_CONTAINS(CAST($f_none_zone_nk_values AS TEXT[]), "regions_csv"."Zone")
    )
  )
  AND (
    CAST($f_product_group_all AS BOOLEAN)
    OR ARRAY_CONTAINS(
      CAST($f_product_group_values AS TEXT[]),
      (
        CASE
          WHEN "orders_csv"."product" IN ('Widget A', 'Widget B')
          THEN 'Widgets'
          WHEN "orders_csv"."product" IN ('Gadget')
          THEN 'Gadgets'
          ELSE "orders_csv"."product"
        END
      )
    )
  )
  AND (
    NOT CAST($a_actionregion_1_active AS BOOLEAN)
    OR ARRAY_CONTAINS(CAST($a_actionregion_1_values AS TEXT[]), "orders_csv"."region")
  )
GROUP BY
  1
ORDER BY
  "product_group" ASC
```

### Ranked

_No SQL generated: calculation 'Sales Rank' cannot be translated: table calculation RANK() depends on Tableau partitioning/addressing_

