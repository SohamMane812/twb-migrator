# Phase 3 query report

Workbook: `British Airways Reviews.twb`  (sha256 `c42dc5e0e6ee…`)

## Confidence levels per worksheet

| Worksheet | Query id | Status | Metadata | SQL generated | Syntax | Schema-bound | Executed | Matches Tableau |
|---|---|---|---|---|---|---|---|---|
| Aircraft | `q_4d2a6ba2-e834-45a0-8080-f4c1278774db` | **blocked_missing_data** | yes | yes | yes | yes | no | no |
| Map | `q_976f03f5-0fda-49a7-a543-650ff12c96dd` | **blocked_missing_data** | yes | yes | yes | yes | no | no |
| Month | `q_3163908f-5561-470f-bb06-17ca21e3adb6` | **blocked_missing_data** | yes | yes | yes | yes | no | no |
| summary | `q_f6f09e71-320d-4b2a-9b38-55aa50da48bb` | **blocked_missing_data** | yes | yes | yes | yes | no | no |

## Blockers and unsupported semantics

**Aircraft**
- source data not supplied: ['ba_reviews.csv', 'Countries.csv']
- no Tableau output (rendered values or extract) is available to compare results against

**Map**
- source data not supplied: ['ba_reviews.csv', 'Countries.csv']
- no Tableau output (rendered values or extract) is available to compare results against

**Month**
- source data not supplied: ['ba_reviews.csv', 'Countries.csv']
- no Tableau output (rendered values or extract) is available to compare results against

**summary**
- source data not supplied: ['ba_reviews.csv', 'Countries.csv']
- no Tableau output (rendered values or extract) is available to compare results against

## Diagnostics

| Severity | Code | Subject | Message |
|---|---|---|---|
| blocker | SOURCE_DATA_MISSING | table:Countries.csv | Countries.csv is not in the workbook (declared at D:/Projects/British Airways Review Dashboard/Countries.csv); queries cannot execute until it is supplied with --data-dir. |
| blocker | SOURCE_DATA_MISSING | table:ba_reviews.csv | ba_reviews.csv is not in the workbook (declared at D:/Projects/British Airways Review Dashboard/ba_reviews.csv); queries cannot execute until it is supplied with --data-dir. |
| warning | BIN_COVERAGE_UNCERTAIN | calc:[Aircraft (group)] | Extract metadata estimates ~140 distinct [aircraft] values and the bins list 140. Read literally, nearly every value falls in ['Various']; approx counts are estimates, so how many values stay ungrouped can only be settled with the data. |
| warning | COLLATION_SEMANTICS_UNVERIFIED | field:[federated.1pcnwoo1g4pvph10ksfk00hadk1e].[Continent] | Continent is compared exactly (case- and whitespace-sensitive) in ['filter Continent']. Tableau's collation {'flag': '0', 'name': 'LEN_RGB'} is not documented; if it is case-insensitive, Tableau could match more values. |
| warning | COLLATION_SEMANTICS_UNVERIFIED | field:[federated.1pcnwoo1g4pvph10ksfk00hadk1e].[Country] | Country is compared exactly (case- and whitespace-sensitive) in ['relationship [place]=[Country]']. Tableau's collation {'flag': '0', 'name': 'LEN_RGB'} is not documented; if it is case-insensitive, Tableau could match more values. |
| warning | COLLATION_SEMANTICS_UNVERIFIED | field:[federated.1pcnwoo1g4pvph10ksfk00hadk1e].[aircraft] | Aircraft is compared exactly (case- and whitespace-sensitive) in ['group Aircraft (group)']. Tableau's collation {'flag': '0', 'name': 'LEN_RGB'} is not documented; if it is case-insensitive, Tableau could match more values. |
| warning | COLLATION_SEMANTICS_UNVERIFIED | field:[federated.1pcnwoo1g4pvph10ksfk00hadk1e].[place] | Place is compared exactly (case- and whitespace-sensitive) in ['action Place', 'relationship [place]=[Country]']. Tableau's collation {'flag': '0', 'name': 'LEN_RGB'} is not documented; if it is case-insensitive, Tableau could match more va |
| warning | COLLATION_SEMANTICS_UNVERIFIED | field:[federated.1pcnwoo1g4pvph10ksfk00hadk1e].[seat_type] | Seat Type is compared exactly (case- and whitespace-sensitive) in ['filter Seat Type']. Tableau's collation {'flag': '0', 'name': 'LEN_RGB'} is not documented; if it is case-insensitive, Tableau could match more values. |
| warning | COLLATION_SEMANTICS_UNVERIFIED | field:[federated.1pcnwoo1g4pvph10ksfk00hadk1e].[traveller_type] | Traveller Type is compared exactly (case- and whitespace-sensitive) in ['filter Traveller Type']. Tableau's collation {'flag': '0', 'name': 'LEN_RGB'} is not documented; if it is case-insensitive, Tableau could match more values. |
| warning | GENERATED_GEOGRAPHY_CLIENT_SIDE | worksheet:Map | ['Geometry (generated)', 'Latitude (generated)', 'Longitude (generated)'] are Tableau-generated; the query returns ['none_place'] and geometry must be joined client-side. |
| warning | RELATIONSHIP_CARDINALITY_UNDECLARED | relationship:ba_reviews.csv.[place]=Countries.csv.[Country] | No unique-key / guaranteed-value options are declared, so neither key uniqueness nor referential integrity is known. Check with the data: is the related key unique, and do all base keys match? |
| warning | RELATIONSHIP_FILTER_UNVERIFIED | worksheet:Aircraft | Filter on countries_csv reaches ba_reviews_csv through relationship [place]=[Country] (semi-join). Key matching is exact; base rows without a match are excluded only while the filter is restricted. |
| warning | RELATIONSHIP_FILTER_UNVERIFIED | worksheet:Map | Filter on countries_csv reaches ba_reviews_csv through relationship [place]=[Country] (semi-join). Key matching is exact; base rows without a match are excluded only while the filter is restricted. |
| warning | RELATIONSHIP_FILTER_UNVERIFIED | worksheet:Month | Filter on countries_csv reaches ba_reviews_csv through relationship [place]=[Country] (semi-join). Key matching is exact; base rows without a match are excluded only while the filter is restricted. |
| warning | RELATIONSHIP_FILTER_UNVERIFIED | worksheet:summary | Filter on countries_csv reaches ba_reviews_csv through relationship [place]=[Country] (semi-join). Key matching is exact; base rows without a match are excluded only while the filter is restricted. |
| warning | SEMANTIC_ROLE_MISMATCH | relationship:[place]=[Country] | Join keys carry different geographic roles ([Country].[Name] vs [Country].[ISO3166_2]). |
| warning | TABLEAU_USED_EXTRACT | datasource:federated.1pcnwoo1g4pvph10ksfk00hadk1e | Tableau rendered from an extract refreshed 02/28/2025 07:16:55 PM; results can only be compared with Tableau against that snapshot. |
| warning | TEXT_FILE_LOCALE | table:Countries.csv | Tableau reads Countries.csv with locale 'en_GB'; dates must be parsed the same way when the file is loaded (use --date-format if auto-detection differs). |
| warning | TEXT_FILE_LOCALE | table:ba_reviews.csv | Tableau reads ba_reviews.csv with locale 'en_GB'; dates must be parsed the same way when the file is loaded (use --date-format if auto-detection differs). |
| warning | UNUSUAL_WHITESPACE | bin:[Aircraft (group)]:Various | Member 'Boeing\xa0777' contains NO-BREAK SPACE; match exactly. |
| info | BIN_CASE_VARIANTS | bin:[Aircraft (group)]:Various | 140 members but 134 case-insensitively distinct; Tableau lists each spelling separately, so matching must be case-sensitive. Variants: [['A320 neo', 'A320 Neo'], ['A320neo', 'A320Neo', 'A320NEO'], ['A321 neo', 'A321 Neo'], ['A321neo', 'A321 |
| info | CUSTOM_SQL_NONE | workbook | No custom SQL relations in any datasource; every query is reconstructed from worksheet and datasource metadata. Tableau's runtime SQL is not stored in a TWB. |
| info | DEFAULT_SORT_ASSUMED | worksheet:Aircraft | Dimensions ['aircraft_group'] are ordered ascending with NULLs last; Tableau's exact default order (and NULL placement) is not verified. |
| info | DEFAULT_SORT_ASSUMED | worksheet:Map | Dimensions ['none_place'] are ordered ascending with NULLs last; Tableau's exact default order (and NULL placement) is not verified. |
| info | DEFAULT_SORT_ASSUMED | worksheet:Month | Dimensions ['tmn_date'] are ordered ascending with NULLs last; Tableau's exact default order (and NULL placement) is not verified. |
| info | MEASURE_NAMES_PIVOT | worksheet:summary | Measure Names/Values: 7 measures are returned as columns of one row per mark; measure_names gives their display order. |

## Card mapping

**Dashboard 1**
- card `40195db4-6c77-4599-a9a3-3b8978f0c9dd/2` → worksheet `summary` → `q_f6f09e71-320d-4b2a-9b38-55aa50da48bb`
- card `40195db4-6c77-4599-a9a3-3b8978f0c9dd/3` → worksheet `Month` → `q_3163908f-5561-470f-bb06-17ca21e3adb6`
- card `40195db4-6c77-4599-a9a3-3b8978f0c9dd/4` → worksheet `Map` → `q_976f03f5-0fda-49a7-a543-650ff12c96dd`
- card `40195db4-6c77-4599-a9a3-3b8978f0c9dd/11` → worksheet `Aircraft` → `q_4d2a6ba2-e834-45a0-8080-f4c1278774db`
- control #9 (parameter_control) binds ['p_parameter_1'] → 3 queries
- control #5 (filter_control) binds ['f_tmn_date_qk_all', 'f_tmn_date_qk_max', 'f_tmn_date_qk_min'] → 4 queries
- control #7 (filter_control) binds ['f_none_seat_type_nk_all', 'f_none_seat_type_nk_values'] → 4 queries
- control #6 (filter_control) binds ['f_none_traveller_type_nk_all', 'f_none_traveller_type_nk_values'] → 4 queries
- control #8 (filter_control) binds ['f_aircraft_group_all', 'f_aircraft_group_values'] → 4 queries
- control #13 (filter_control) binds ['f_none_continent_nk_all', 'f_none_continent_nk_values'] → 4 queries
- action Filter 1 (generated) from `Month` binds ['a_action1_d25cc4d590c54a01b6cde1855bcab3eb_active', 'a_action1_d25cc4d590c54a01b6cde1855bcab3eb_values'] → 3 queries
- action Filter 2 (generated) from `Map` binds ['a_action2_60af29553d0e48678329f444bea25d5c_active', 'a_action2_60af29553d0e48678329f444bea25d5c_values'] → 3 queries
- action Filter 3 (generated) from `Aircraft` binds ['a_action3_809d254237f0479284dabc1762a343db_active', 'a_action3_809d254237f0479284dabc1762a343db_values'] → 3 queries

## SQL (parameterized)

### Aircraft

```sql
SELECT
  (
    CASE
      WHEN "ba_reviews_csv"."aircraft" IN (
        '777',
        '777-300 and A320',
        '787',
        'A19',
        'A219',
        'A230',
        'A318',
        'A319 / A380 / Boeing 737',
        'A319 / Boeing 747',
        'A319 / Boeing 747-400',
        'A319 / Boeing 777',
        'A319 / Boeing 787-8',
        'A319 / Boeing 787-9',
        'A319 / Boeing 789',
        'A319 / Boeing777',
        'A319/320',
        'A319/A320',
        'A320 / Boeing 747-400',
        'A320 / Boeing 767',
        'A320 / Boeing 777',
        'A320 / Boeing 777-200',
        'A320 / Boeing 787',
        'A320 / Boeing 787-9',
        'A320 A350',
        'A320 Finnair',
        'A320 neo',
        'A320 Neo',
        'A320-200',
        'A320-233',
        'A320, A380',
        'A320, Boeing 787',
        'A320/319',
        'A320/A319',
        'A320/B788',
        'A320neo',
        'A320Neo',
        'A320NEO',
        'A321 / Boeing 747-400',
        'A321 / Boeing 777',
        'A321 / Boeing 777-300',
        'A321 / Boeing 787-9',
        'A321 neo',
        'A321 Neo',
        'A321-200',
        'A321-neo',
        'A321neo',
        'A321Neo',
        'A321NEO',
        'A322',
        'A330',
        'A340-300',
        'A340-300, A320',
        'A350',
        'A350-1000',
        'A380 / A319',
        'A380 / A320',
        'A380 / Boeing 747-400',
        'A380 / Boeing 777',
        'A380 and 747',
        'A380 and Boeing 747',
        'A380 and Boeing 767',
        'A380 and Boeing 777',
        'A380-800',
        'A380/A320',
        'Airbus A32',
        'Airbus A320',
        'B737-400 / A380 / A319',
        'B747-400',
        'B747-400 in retro',
        'B777',
        'B777-200',
        'B777-300ER / A320 / A380',
        'Boeing 737',
        'Boeing 737 800',
        'Boeing 737-800',
        'Boeing 744',
        'Boeing 747 / 777',
        'Boeing 747 / A320',
        'Boeing 747 / A380',
        'Boeing 747 & A319',
        'Boeing 747 400',
        'Boeing 747 and Boeing 777',
        'Boeing 747-400 / 777',
        'Boeing 747-400 / 777-200',
        'Boeing 747-400 / A319',
        'Boeing 747-400 / A320',
        'Boeing 747-400 / A380',
        'Boeing 747-400 /A380',
        'Boeing 747-400 & A320/321',
        'Boeing 757',
        'Boeing 767',
        'Boeing 767-300',
        'Boeing 767, A319',
        'Boeing 777',
        'Boeing 777 - 200',
        'Boeing 777 -200',
        'Boeing 777 / 747',
        'Boeing 777 / A320',
        'Boeing 777 / A380',
        'Boeing 777 200',
        'Boeing 777 200/300',
        'Boeing 777 and Boeing 787',
        'Boeing 777-200 / 747-400',
        'Boeing 777-200 / 787-9 / A319/ 320',
        'Boeing 777-200 and A319',
        'Boeing 777-200 ER',
        'Boeing 777-200/300',
        'Boeing 777-200ER',
        'Boeing 777-236 ER',
        'Boeing 777-300',
        'Boeing 777-300 / A380',
        'Boeing 777-300ER',
        'Boeing 777-300ER / A320',
        'Boeing 787 / A320',
        'Boeing 787 Dreamliner',
        'Boeing 787-10',
        'Boeing 787-8',
        'Boeing 787-8 / 787-9',
        'Boeing 787-800',
        'Boeing 787-9',
        'Boeing 787-9 / 777',
        'Boeing 787-9 / A319',
        'Boeing 787-9 / A380-800',
        'Boeing 787-9, A320-200',
        'Boeing 787-9, A380',
        'Boeing 787-900',
        'Boeing 787(9)',
        'Boieng 777-200',
        'Dreamliner',
        'E-190',
        'E170 / A319',
        'E190',
        'EMB190',
        'Embraer',
        'Embraer 170',
        'Embraer 190',
        'Embraer 195',
        'Embraer-190',
        'SAAB 2000',
        'Various'
      )
      THEN 'Various'
      ELSE "ba_reviews_csv"."aircraft"
    END
  ) AS "aircraft_group",
  AVG(
    (
      CASE CAST($p_parameter_1 AS TEXT)
        WHEN 'Overall Rating'
        THEN "ba_reviews_csv"."rating"
        WHEN 'Cabin Staff Service'
        THEN "ba_reviews_csv"."cabin_staff_service"
        WHEN 'Entertainment'
        THEN "ba_reviews_csv"."entertainment"
        WHEN 'Food'
        THEN "ba_reviews_csv"."food_beverages"
        WHEN 'Ground Service'
        THEN "ba_reviews_csv"."ground_service"
        WHEN 'Seat Comfort'
        THEN "ba_reviews_csv"."seat_comfort"
        WHEN 'Value'
        THEN "ba_reviews_csv"."value_for_money"
      END
    )
  ) AS "avg_calculation_467529988195790848",
  COUNT(*) AS "cnt_ba_reviews_csv_693b5ad7c0cc43c9ab5e245d8fb67e5f"
FROM "ba_reviews_csv"
WHERE
  (
    CAST($f_aircraft_group_all AS BOOLEAN)
    OR ARRAY_CONTAINS(
      CAST($f_aircraft_group_values AS TEXT[]),
      (
        CASE
          WHEN "ba_reviews_csv"."aircraft" IN (
            '777',
            '777-300 and A320',
            '787',
            'A19',
            'A219',
            'A230',
            'A318',
            'A319 / A380 / Boeing 737',
            'A319 / Boeing 747',
            'A319 / Boeing 747-400',
            'A319 / Boeing 777',
            'A319 / Boeing 787-8',
            'A319 / Boeing 787-9',
            'A319 / Boeing 789',
            'A319 / Boeing777',
            'A319/320',
            'A319/A320',
            'A320 / Boeing 747-400',
            'A320 / Boeing 767',
            'A320 / Boeing 777',
            'A320 / Boeing 777-200',
            'A320 / Boeing 787',
            'A320 / Boeing 787-9',
            'A320 A350',
            'A320 Finnair',
            'A320 neo',
            'A320 Neo',
            'A320-200',
            'A320-233',
            'A320, A380',
            'A320, Boeing 787',
            'A320/319',
            'A320/A319',
            'A320/B788',
            'A320neo',
            'A320Neo',
            'A320NEO',
            'A321 / Boeing 747-400',
            'A321 / Boeing 777',
            'A321 / Boeing 777-300',
            'A321 / Boeing 787-9',
            'A321 neo',
            'A321 Neo',
            'A321-200',
            'A321-neo',
            'A321neo',
            'A321Neo',
            'A321NEO',
            'A322',
            'A330',
            'A340-300',
            'A340-300, A320',
            'A350',
            'A350-1000',
            'A380 / A319',
            'A380 / A320',
            'A380 / Boeing 747-400',
            'A380 / Boeing 777',
            'A380 and 747',
            'A380 and Boeing 747',
            'A380 and Boeing 767',
            'A380 and Boeing 777',
            'A380-800',
            'A380/A320',
            'Airbus A32',
            'Airbus A320',
            'B737-400 / A380 / A319',
            'B747-400',
            'B747-400 in retro',
            'B777',
            'B777-200',
            'B777-300ER / A320 / A380',
            'Boeing 737',
            'Boeing 737 800',
            'Boeing 737-800',
            'Boeing 744',
            'Boeing 747 / 777',
            'Boeing 747 / A320',
            'Boeing 747 / A380',
            'Boeing 747 & A319',
            'Boeing 747 400',
            'Boeing 747 and Boeing 777',
            'Boeing 747-400 / 777',
            'Boeing 747-400 / 777-200',
            'Boeing 747-400 / A319',
            'Boeing 747-400 / A320',
            'Boeing 747-400 / A380',
            'Boeing 747-400 /A380',
            'Boeing 747-400 & A320/321',
            'Boeing 757',
            'Boeing 767',
            'Boeing 767-300',
            'Boeing 767, A319',
            'Boeing 777',
            'Boeing 777 - 200',
            'Boeing 777 -200',
            'Boeing 777 / 747',
            'Boeing 777 / A320',
            'Boeing 777 / A380',
            'Boeing 777 200',
            'Boeing 777 200/300',
            'Boeing 777 and Boeing 787',
            'Boeing 777-200 / 747-400',
            'Boeing 777-200 / 787-9 / A319/ 320',
            'Boeing 777-200 and A319',
            'Boeing 777-200 ER',
            'Boeing 777-200/300',
            'Boeing 777-200ER',
            'Boeing 777-236 ER',
            'Boeing 777-300',
            'Boeing 777-300 / A380',
            'Boeing 777-300ER',
            'Boeing 777-300ER / A320',
            'Boeing 787 / A320',
            'Boeing 787 Dreamliner',
            'Boeing 787-10',
            'Boeing 787-8',
            'Boeing 787-8 / 787-9',
            'Boeing 787-800',
            'Boeing 787-9',
            'Boeing 787-9 / 777',
            'Boeing 787-9 / A319',
            'Boeing 787-9 / A380-800',
            'Boeing 787-9, A320-200',
            'Boeing 787-9, A380',
            'Boeing 787-900',
            'Boeing 787(9)',
            'Boieng 777-200',
            'Dreamliner',
            'E-190',
            'E170 / A319',
            'E190',
            'EMB190',
            'Embraer',
            'Embraer 170',
            'Embraer 190',
            'Embraer 195',
            'Embraer-190',
            'SAAB 2000',
            'Various'
          )
          THEN 'Various'
          ELSE "ba_reviews_csv"."aircraft"
        END
      )
    )
  )
  AND (
    CAST($f_none_continent_nk_all AS BOOLEAN)
    OR "ba_reviews_csv"."place" IN (
      SELECT
        "countries_csv"."Country"
      FROM "countries_csv"
      WHERE
        ARRAY_CONTAINS(CAST($f_none_continent_nk_values AS TEXT[]), "countries_csv"."Continent")
    )
  )
  AND (
    CAST($f_none_seat_type_nk_all AS BOOLEAN)
    OR ARRAY_CONTAINS(CAST($f_none_seat_type_nk_values AS TEXT[]), "ba_reviews_csv"."seat_type")
  )
  AND (
    CAST($f_none_traveller_type_nk_all AS BOOLEAN)
    OR ARRAY_CONTAINS(
      CAST($f_none_traveller_type_nk_values AS TEXT[]),
      "ba_reviews_csv"."traveller_type"
    )
  )
  AND (
    CAST($f_tmn_date_qk_all AS BOOLEAN)
    OR (
      NOT CAST(DATE_TRUNC('MONTH', "ba_reviews_csv"."date") AS DATE) IS NULL
      AND (
        (
          CAST($f_tmn_date_qk_min AS DATE) IS NULL
          OR CAST(DATE_TRUNC('MONTH', "ba_reviews_csv"."date") AS DATE) >= CAST($f_tmn_date_qk_min AS DATE)
        )
        AND (
          CAST($f_tmn_date_qk_max AS DATE) IS NULL
          OR CAST(DATE_TRUNC('MONTH', "ba_reviews_csv"."date") AS DATE) <= CAST($f_tmn_date_qk_max AS DATE)
        )
      )
    )
  )
  AND (
    NOT CAST($a_action1_d25cc4d590c54a01b6cde1855bcab3eb_active AS BOOLEAN)
    OR ARRAY_CONTAINS(
      CAST($a_action1_d25cc4d590c54a01b6cde1855bcab3eb_values AS DATE[]),
      CAST(DATE_TRUNC('MONTH', "ba_reviews_csv"."date") AS DATE)
    )
  )
  AND (
    NOT CAST($a_action2_60af29553d0e48678329f444bea25d5c_active AS BOOLEAN)
    OR ARRAY_CONTAINS(
      CAST($a_action2_60af29553d0e48678329f444bea25d5c_values AS TEXT[]),
      "ba_reviews_csv"."place"
    )
  )
GROUP BY
  1
ORDER BY
  "avg_calculation_467529988195790848" DESC,
  "aircraft_group" ASC
```

### Map

```sql
SELECT
  "ba_reviews_csv"."place" AS "none_place",
  AVG(
    (
      CASE CAST($p_parameter_1 AS TEXT)
        WHEN 'Overall Rating'
        THEN "ba_reviews_csv"."rating"
        WHEN 'Cabin Staff Service'
        THEN "ba_reviews_csv"."cabin_staff_service"
        WHEN 'Entertainment'
        THEN "ba_reviews_csv"."entertainment"
        WHEN 'Food'
        THEN "ba_reviews_csv"."food_beverages"
        WHEN 'Ground Service'
        THEN "ba_reviews_csv"."ground_service"
        WHEN 'Seat Comfort'
        THEN "ba_reviews_csv"."seat_comfort"
        WHEN 'Value'
        THEN "ba_reviews_csv"."value_for_money"
      END
    )
  ) AS "avg_calculation_467529988195790848",
  COUNT(*) AS "cnt_ba_reviews_csv_693b5ad7c0cc43c9ab5e245d8fb67e5f"
FROM "ba_reviews_csv"
WHERE
  (
    CAST($f_aircraft_group_all AS BOOLEAN)
    OR ARRAY_CONTAINS(
      CAST($f_aircraft_group_values AS TEXT[]),
      (
        CASE
          WHEN "ba_reviews_csv"."aircraft" IN (
            '777',
            '777-300 and A320',
            '787',
            'A19',
            'A219',
            'A230',
            'A318',
            'A319 / A380 / Boeing 737',
            'A319 / Boeing 747',
            'A319 / Boeing 747-400',
            'A319 / Boeing 777',
            'A319 / Boeing 787-8',
            'A319 / Boeing 787-9',
            'A319 / Boeing 789',
            'A319 / Boeing777',
            'A319/320',
            'A319/A320',
            'A320 / Boeing 747-400',
            'A320 / Boeing 767',
            'A320 / Boeing 777',
            'A320 / Boeing 777-200',
            'A320 / Boeing 787',
            'A320 / Boeing 787-9',
            'A320 A350',
            'A320 Finnair',
            'A320 neo',
            'A320 Neo',
            'A320-200',
            'A320-233',
            'A320, A380',
            'A320, Boeing 787',
            'A320/319',
            'A320/A319',
            'A320/B788',
            'A320neo',
            'A320Neo',
            'A320NEO',
            'A321 / Boeing 747-400',
            'A321 / Boeing 777',
            'A321 / Boeing 777-300',
            'A321 / Boeing 787-9',
            'A321 neo',
            'A321 Neo',
            'A321-200',
            'A321-neo',
            'A321neo',
            'A321Neo',
            'A321NEO',
            'A322',
            'A330',
            'A340-300',
            'A340-300, A320',
            'A350',
            'A350-1000',
            'A380 / A319',
            'A380 / A320',
            'A380 / Boeing 747-400',
            'A380 / Boeing 777',
            'A380 and 747',
            'A380 and Boeing 747',
            'A380 and Boeing 767',
            'A380 and Boeing 777',
            'A380-800',
            'A380/A320',
            'Airbus A32',
            'Airbus A320',
            'B737-400 / A380 / A319',
            'B747-400',
            'B747-400 in retro',
            'B777',
            'B777-200',
            'B777-300ER / A320 / A380',
            'Boeing 737',
            'Boeing 737 800',
            'Boeing 737-800',
            'Boeing 744',
            'Boeing 747 / 777',
            'Boeing 747 / A320',
            'Boeing 747 / A380',
            'Boeing 747 & A319',
            'Boeing 747 400',
            'Boeing 747 and Boeing 777',
            'Boeing 747-400 / 777',
            'Boeing 747-400 / 777-200',
            'Boeing 747-400 / A319',
            'Boeing 747-400 / A320',
            'Boeing 747-400 / A380',
            'Boeing 747-400 /A380',
            'Boeing 747-400 & A320/321',
            'Boeing 757',
            'Boeing 767',
            'Boeing 767-300',
            'Boeing 767, A319',
            'Boeing 777',
            'Boeing 777 - 200',
            'Boeing 777 -200',
            'Boeing 777 / 747',
            'Boeing 777 / A320',
            'Boeing 777 / A380',
            'Boeing 777 200',
            'Boeing 777 200/300',
            'Boeing 777 and Boeing 787',
            'Boeing 777-200 / 747-400',
            'Boeing 777-200 / 787-9 / A319/ 320',
            'Boeing 777-200 and A319',
            'Boeing 777-200 ER',
            'Boeing 777-200/300',
            'Boeing 777-200ER',
            'Boeing 777-236 ER',
            'Boeing 777-300',
            'Boeing 777-300 / A380',
            'Boeing 777-300ER',
            'Boeing 777-300ER / A320',
            'Boeing 787 / A320',
            'Boeing 787 Dreamliner',
            'Boeing 787-10',
            'Boeing 787-8',
            'Boeing 787-8 / 787-9',
            'Boeing 787-800',
            'Boeing 787-9',
            'Boeing 787-9 / 777',
            'Boeing 787-9 / A319',
            'Boeing 787-9 / A380-800',
            'Boeing 787-9, A320-200',
            'Boeing 787-9, A380',
            'Boeing 787-900',
            'Boeing 787(9)',
            'Boieng 777-200',
            'Dreamliner',
            'E-190',
            'E170 / A319',
            'E190',
            'EMB190',
            'Embraer',
            'Embraer 170',
            'Embraer 190',
            'Embraer 195',
            'Embraer-190',
            'SAAB 2000',
            'Various'
          )
          THEN 'Various'
          ELSE "ba_reviews_csv"."aircraft"
        END
      )
    )
  )
  AND (
    CAST($f_none_continent_nk_all AS BOOLEAN)
    OR "ba_reviews_csv"."place" IN (
      SELECT
        "countries_csv"."Country"
      FROM "countries_csv"
      WHERE
        ARRAY_CONTAINS(CAST($f_none_continent_nk_values AS TEXT[]), "countries_csv"."Continent")
    )
  )
  AND (
    CAST($f_none_seat_type_nk_all AS BOOLEAN)
    OR ARRAY_CONTAINS(CAST($f_none_seat_type_nk_values AS TEXT[]), "ba_reviews_csv"."seat_type")
  )
  AND (
    CAST($f_none_traveller_type_nk_all AS BOOLEAN)
    OR ARRAY_CONTAINS(
      CAST($f_none_traveller_type_nk_values AS TEXT[]),
      "ba_reviews_csv"."traveller_type"
    )
  )
  AND (
    CAST($f_tmn_date_qk_all AS BOOLEAN)
    OR (
      NOT CAST(DATE_TRUNC('MONTH', "ba_reviews_csv"."date") AS DATE) IS NULL
      AND (
        (
          CAST($f_tmn_date_qk_min AS DATE) IS NULL
          OR CAST(DATE_TRUNC('MONTH', "ba_reviews_csv"."date") AS DATE) >= CAST($f_tmn_date_qk_min AS DATE)
        )
        AND (
          CAST($f_tmn_date_qk_max AS DATE) IS NULL
          OR CAST(DATE_TRUNC('MONTH', "ba_reviews_csv"."date") AS DATE) <= CAST($f_tmn_date_qk_max AS DATE)
        )
      )
    )
  )
  AND (
    NOT CAST($a_action3_809d254237f0479284dabc1762a343db_active AS BOOLEAN)
    OR ARRAY_CONTAINS(
      CAST($a_action3_809d254237f0479284dabc1762a343db_values AS TEXT[]),
      (
        CASE
          WHEN "ba_reviews_csv"."aircraft" IN (
            '777',
            '777-300 and A320',
            '787',
            'A19',
            'A219',
            'A230',
            'A318',
            'A319 / A380 / Boeing 737',
            'A319 / Boeing 747',
            'A319 / Boeing 747-400',
            'A319 / Boeing 777',
            'A319 / Boeing 787-8',
            'A319 / Boeing 787-9',
            'A319 / Boeing 789',
            'A319 / Boeing777',
            'A319/320',
            'A319/A320',
            'A320 / Boeing 747-400',
            'A320 / Boeing 767',
            'A320 / Boeing 777',
            'A320 / Boeing 777-200',
            'A320 / Boeing 787',
            'A320 / Boeing 787-9',
            'A320 A350',
            'A320 Finnair',
            'A320 neo',
            'A320 Neo',
            'A320-200',
            'A320-233',
            'A320, A380',
            'A320, Boeing 787',
            'A320/319',
            'A320/A319',
            'A320/B788',
            'A320neo',
            'A320Neo',
            'A320NEO',
            'A321 / Boeing 747-400',
            'A321 / Boeing 777',
            'A321 / Boeing 777-300',
            'A321 / Boeing 787-9',
            'A321 neo',
            'A321 Neo',
            'A321-200',
            'A321-neo',
            'A321neo',
            'A321Neo',
            'A321NEO',
            'A322',
            'A330',
            'A340-300',
            'A340-300, A320',
            'A350',
            'A350-1000',
            'A380 / A319',
            'A380 / A320',
            'A380 / Boeing 747-400',
            'A380 / Boeing 777',
            'A380 and 747',
            'A380 and Boeing 747',
            'A380 and Boeing 767',
            'A380 and Boeing 777',
            'A380-800',
            'A380/A320',
            'Airbus A32',
            'Airbus A320',
            'B737-400 / A380 / A319',
            'B747-400',
            'B747-400 in retro',
            'B777',
            'B777-200',
            'B777-300ER / A320 / A380',
            'Boeing 737',
            'Boeing 737 800',
            'Boeing 737-800',
            'Boeing 744',
            'Boeing 747 / 777',
            'Boeing 747 / A320',
            'Boeing 747 / A380',
            'Boeing 747 & A319',
            'Boeing 747 400',
            'Boeing 747 and Boeing 777',
            'Boeing 747-400 / 777',
            'Boeing 747-400 / 777-200',
            'Boeing 747-400 / A319',
            'Boeing 747-400 / A320',
            'Boeing 747-400 / A380',
            'Boeing 747-400 /A380',
            'Boeing 747-400 & A320/321',
            'Boeing 757',
            'Boeing 767',
            'Boeing 767-300',
            'Boeing 767, A319',
            'Boeing 777',
            'Boeing 777 - 200',
            'Boeing 777 -200',
            'Boeing 777 / 747',
            'Boeing 777 / A320',
            'Boeing 777 / A380',
            'Boeing 777 200',
            'Boeing 777 200/300',
            'Boeing 777 and Boeing 787',
            'Boeing 777-200 / 747-400',
            'Boeing 777-200 / 787-9 / A319/ 320',
            'Boeing 777-200 and A319',
            'Boeing 777-200 ER',
            'Boeing 777-200/300',
            'Boeing 777-200ER',
            'Boeing 777-236 ER',
            'Boeing 777-300',
            'Boeing 777-300 / A380',
            'Boeing 777-300ER',
            'Boeing 777-300ER / A320',
            'Boeing 787 / A320',
            'Boeing 787 Dreamliner',
            'Boeing 787-10',
            'Boeing 787-8',
            'Boeing 787-8 / 787-9',
            'Boeing 787-800',
            'Boeing 787-9',
            'Boeing 787-9 / 777',
            'Boeing 787-9 / A319',
            'Boeing 787-9 / A380-800',
            'Boeing 787-9, A320-200',
            'Boeing 787-9, A380',
            'Boeing 787-900',
            'Boeing 787(9)',
            'Boieng 777-200',
            'Dreamliner',
            'E-190',
            'E170 / A319',
            'E190',
            'EMB190',
            'Embraer',
            'Embraer 170',
            'Embraer 190',
            'Embraer 195',
            'Embraer-190',
            'SAAB 2000',
            'Various'
          )
          THEN 'Various'
          ELSE "ba_reviews_csv"."aircraft"
        END
      )
    )
  )
  AND (
    NOT CAST($a_action1_d25cc4d590c54a01b6cde1855bcab3eb_active AS BOOLEAN)
    OR ARRAY_CONTAINS(
      CAST($a_action1_d25cc4d590c54a01b6cde1855bcab3eb_values AS DATE[]),
      CAST(DATE_TRUNC('MONTH', "ba_reviews_csv"."date") AS DATE)
    )
  )
GROUP BY
  1
ORDER BY
  "none_place" ASC
```

### Month

```sql
SELECT
  CAST(DATE_TRUNC('MONTH', "ba_reviews_csv"."date") AS DATE) AS "tmn_date",
  AVG(
    (
      CASE CAST($p_parameter_1 AS TEXT)
        WHEN 'Overall Rating'
        THEN "ba_reviews_csv"."rating"
        WHEN 'Cabin Staff Service'
        THEN "ba_reviews_csv"."cabin_staff_service"
        WHEN 'Entertainment'
        THEN "ba_reviews_csv"."entertainment"
        WHEN 'Food'
        THEN "ba_reviews_csv"."food_beverages"
        WHEN 'Ground Service'
        THEN "ba_reviews_csv"."ground_service"
        WHEN 'Seat Comfort'
        THEN "ba_reviews_csv"."seat_comfort"
        WHEN 'Value'
        THEN "ba_reviews_csv"."value_for_money"
      END
    )
  ) AS "avg_calculation_467529988195790848"
FROM "ba_reviews_csv"
WHERE
  (
    CAST($f_aircraft_group_all AS BOOLEAN)
    OR ARRAY_CONTAINS(
      CAST($f_aircraft_group_values AS TEXT[]),
      (
        CASE
          WHEN "ba_reviews_csv"."aircraft" IN (
            '777',
            '777-300 and A320',
            '787',
            'A19',
            'A219',
            'A230',
            'A318',
            'A319 / A380 / Boeing 737',
            'A319 / Boeing 747',
            'A319 / Boeing 747-400',
            'A319 / Boeing 777',
            'A319 / Boeing 787-8',
            'A319 / Boeing 787-9',
            'A319 / Boeing 789',
            'A319 / Boeing777',
            'A319/320',
            'A319/A320',
            'A320 / Boeing 747-400',
            'A320 / Boeing 767',
            'A320 / Boeing 777',
            'A320 / Boeing 777-200',
            'A320 / Boeing 787',
            'A320 / Boeing 787-9',
            'A320 A350',
            'A320 Finnair',
            'A320 neo',
            'A320 Neo',
            'A320-200',
            'A320-233',
            'A320, A380',
            'A320, Boeing 787',
            'A320/319',
            'A320/A319',
            'A320/B788',
            'A320neo',
            'A320Neo',
            'A320NEO',
            'A321 / Boeing 747-400',
            'A321 / Boeing 777',
            'A321 / Boeing 777-300',
            'A321 / Boeing 787-9',
            'A321 neo',
            'A321 Neo',
            'A321-200',
            'A321-neo',
            'A321neo',
            'A321Neo',
            'A321NEO',
            'A322',
            'A330',
            'A340-300',
            'A340-300, A320',
            'A350',
            'A350-1000',
            'A380 / A319',
            'A380 / A320',
            'A380 / Boeing 747-400',
            'A380 / Boeing 777',
            'A380 and 747',
            'A380 and Boeing 747',
            'A380 and Boeing 767',
            'A380 and Boeing 777',
            'A380-800',
            'A380/A320',
            'Airbus A32',
            'Airbus A320',
            'B737-400 / A380 / A319',
            'B747-400',
            'B747-400 in retro',
            'B777',
            'B777-200',
            'B777-300ER / A320 / A380',
            'Boeing 737',
            'Boeing 737 800',
            'Boeing 737-800',
            'Boeing 744',
            'Boeing 747 / 777',
            'Boeing 747 / A320',
            'Boeing 747 / A380',
            'Boeing 747 & A319',
            'Boeing 747 400',
            'Boeing 747 and Boeing 777',
            'Boeing 747-400 / 777',
            'Boeing 747-400 / 777-200',
            'Boeing 747-400 / A319',
            'Boeing 747-400 / A320',
            'Boeing 747-400 / A380',
            'Boeing 747-400 /A380',
            'Boeing 747-400 & A320/321',
            'Boeing 757',
            'Boeing 767',
            'Boeing 767-300',
            'Boeing 767, A319',
            'Boeing 777',
            'Boeing 777 - 200',
            'Boeing 777 -200',
            'Boeing 777 / 747',
            'Boeing 777 / A320',
            'Boeing 777 / A380',
            'Boeing 777 200',
            'Boeing 777 200/300',
            'Boeing 777 and Boeing 787',
            'Boeing 777-200 / 747-400',
            'Boeing 777-200 / 787-9 / A319/ 320',
            'Boeing 777-200 and A319',
            'Boeing 777-200 ER',
            'Boeing 777-200/300',
            'Boeing 777-200ER',
            'Boeing 777-236 ER',
            'Boeing 777-300',
            'Boeing 777-300 / A380',
            'Boeing 777-300ER',
            'Boeing 777-300ER / A320',
            'Boeing 787 / A320',
            'Boeing 787 Dreamliner',
            'Boeing 787-10',
            'Boeing 787-8',
            'Boeing 787-8 / 787-9',
            'Boeing 787-800',
            'Boeing 787-9',
            'Boeing 787-9 / 777',
            'Boeing 787-9 / A319',
            'Boeing 787-9 / A380-800',
            'Boeing 787-9, A320-200',
            'Boeing 787-9, A380',
            'Boeing 787-900',
            'Boeing 787(9)',
            'Boieng 777-200',
            'Dreamliner',
            'E-190',
            'E170 / A319',
            'E190',
            'EMB190',
            'Embraer',
            'Embraer 170',
            'Embraer 190',
            'Embraer 195',
            'Embraer-190',
            'SAAB 2000',
            'Various'
          )
          THEN 'Various'
          ELSE "ba_reviews_csv"."aircraft"
        END
      )
    )
  )
  AND (
    CAST($f_none_continent_nk_all AS BOOLEAN)
    OR "ba_reviews_csv"."place" IN (
      SELECT
        "countries_csv"."Country"
      FROM "countries_csv"
      WHERE
        ARRAY_CONTAINS(CAST($f_none_continent_nk_values AS TEXT[]), "countries_csv"."Continent")
    )
  )
  AND (
    CAST($f_none_seat_type_nk_all AS BOOLEAN)
    OR ARRAY_CONTAINS(CAST($f_none_seat_type_nk_values AS TEXT[]), "ba_reviews_csv"."seat_type")
  )
  AND (
    CAST($f_none_traveller_type_nk_all AS BOOLEAN)
    OR ARRAY_CONTAINS(
      CAST($f_none_traveller_type_nk_values AS TEXT[]),
      "ba_reviews_csv"."traveller_type"
    )
  )
  AND (
    CAST($f_tmn_date_qk_all AS BOOLEAN)
    OR (
      NOT CAST(DATE_TRUNC('MONTH', "ba_reviews_csv"."date") AS DATE) IS NULL
      AND (
        (
          CAST($f_tmn_date_qk_min AS DATE) IS NULL
          OR CAST(DATE_TRUNC('MONTH', "ba_reviews_csv"."date") AS DATE) >= CAST($f_tmn_date_qk_min AS DATE)
        )
        AND (
          CAST($f_tmn_date_qk_max AS DATE) IS NULL
          OR CAST(DATE_TRUNC('MONTH', "ba_reviews_csv"."date") AS DATE) <= CAST($f_tmn_date_qk_max AS DATE)
        )
      )
    )
  )
  AND (
    NOT CAST($a_action3_809d254237f0479284dabc1762a343db_active AS BOOLEAN)
    OR ARRAY_CONTAINS(
      CAST($a_action3_809d254237f0479284dabc1762a343db_values AS TEXT[]),
      (
        CASE
          WHEN "ba_reviews_csv"."aircraft" IN (
            '777',
            '777-300 and A320',
            '787',
            'A19',
            'A219',
            'A230',
            'A318',
            'A319 / A380 / Boeing 737',
            'A319 / Boeing 747',
            'A319 / Boeing 747-400',
            'A319 / Boeing 777',
            'A319 / Boeing 787-8',
            'A319 / Boeing 787-9',
            'A319 / Boeing 789',
            'A319 / Boeing777',
            'A319/320',
            'A319/A320',
            'A320 / Boeing 747-400',
            'A320 / Boeing 767',
            'A320 / Boeing 777',
            'A320 / Boeing 777-200',
            'A320 / Boeing 787',
            'A320 / Boeing 787-9',
            'A320 A350',
            'A320 Finnair',
            'A320 neo',
            'A320 Neo',
            'A320-200',
            'A320-233',
            'A320, A380',
            'A320, Boeing 787',
            'A320/319',
            'A320/A319',
            'A320/B788',
            'A320neo',
            'A320Neo',
            'A320NEO',
            'A321 / Boeing 747-400',
            'A321 / Boeing 777',
            'A321 / Boeing 777-300',
            'A321 / Boeing 787-9',
            'A321 neo',
            'A321 Neo',
            'A321-200',
            'A321-neo',
            'A321neo',
            'A321Neo',
            'A321NEO',
            'A322',
            'A330',
            'A340-300',
            'A340-300, A320',
            'A350',
            'A350-1000',
            'A380 / A319',
            'A380 / A320',
            'A380 / Boeing 747-400',
            'A380 / Boeing 777',
            'A380 and 747',
            'A380 and Boeing 747',
            'A380 and Boeing 767',
            'A380 and Boeing 777',
            'A380-800',
            'A380/A320',
            'Airbus A32',
            'Airbus A320',
            'B737-400 / A380 / A319',
            'B747-400',
            'B747-400 in retro',
            'B777',
            'B777-200',
            'B777-300ER / A320 / A380',
            'Boeing 737',
            'Boeing 737 800',
            'Boeing 737-800',
            'Boeing 744',
            'Boeing 747 / 777',
            'Boeing 747 / A320',
            'Boeing 747 / A380',
            'Boeing 747 & A319',
            'Boeing 747 400',
            'Boeing 747 and Boeing 777',
            'Boeing 747-400 / 777',
            'Boeing 747-400 / 777-200',
            'Boeing 747-400 / A319',
            'Boeing 747-400 / A320',
            'Boeing 747-400 / A380',
            'Boeing 747-400 /A380',
            'Boeing 747-400 & A320/321',
            'Boeing 757',
            'Boeing 767',
            'Boeing 767-300',
            'Boeing 767, A319',
            'Boeing 777',
            'Boeing 777 - 200',
            'Boeing 777 -200',
            'Boeing 777 / 747',
            'Boeing 777 / A320',
            'Boeing 777 / A380',
            'Boeing 777 200',
            'Boeing 777 200/300',
            'Boeing 777 and Boeing 787',
            'Boeing 777-200 / 747-400',
            'Boeing 777-200 / 787-9 / A319/ 320',
            'Boeing 777-200 and A319',
            'Boeing 777-200 ER',
            'Boeing 777-200/300',
            'Boeing 777-200ER',
            'Boeing 777-236 ER',
            'Boeing 777-300',
            'Boeing 777-300 / A380',
            'Boeing 777-300ER',
            'Boeing 777-300ER / A320',
            'Boeing 787 / A320',
            'Boeing 787 Dreamliner',
            'Boeing 787-10',
            'Boeing 787-8',
            'Boeing 787-8 / 787-9',
            'Boeing 787-800',
            'Boeing 787-9',
            'Boeing 787-9 / 777',
            'Boeing 787-9 / A319',
            'Boeing 787-9 / A380-800',
            'Boeing 787-9, A320-200',
            'Boeing 787-9, A380',
            'Boeing 787-900',
            'Boeing 787(9)',
            'Boieng 777-200',
            'Dreamliner',
            'E-190',
            'E170 / A319',
            'E190',
            'EMB190',
            'Embraer',
            'Embraer 170',
            'Embraer 190',
            'Embraer 195',
            'Embraer-190',
            'SAAB 2000',
            'Various'
          )
          THEN 'Various'
          ELSE "ba_reviews_csv"."aircraft"
        END
      )
    )
  )
  AND (
    NOT CAST($a_action2_60af29553d0e48678329f444bea25d5c_active AS BOOLEAN)
    OR ARRAY_CONTAINS(
      CAST($a_action2_60af29553d0e48678329f444bea25d5c_values AS TEXT[]),
      "ba_reviews_csv"."place"
    )
  )
GROUP BY
  1
ORDER BY
  "tmn_date" ASC
```

### summary

```sql
SELECT
  AVG("ba_reviews_csv"."rating") AS "avg_rating",
  AVG("ba_reviews_csv"."cabin_staff_service") AS "avg_cabin_staff_service",
  AVG("ba_reviews_csv"."entertainment") AS "avg_entertainment",
  AVG("ba_reviews_csv"."food_beverages") AS "avg_food_beverages",
  AVG("ba_reviews_csv"."ground_service") AS "avg_ground_service",
  AVG("ba_reviews_csv"."seat_comfort") AS "avg_seat_comfort",
  AVG("ba_reviews_csv"."value_for_money") AS "avg_value_for_money"
FROM "ba_reviews_csv"
WHERE
  (
    CAST($f_aircraft_group_all AS BOOLEAN)
    OR ARRAY_CONTAINS(
      CAST($f_aircraft_group_values AS TEXT[]),
      (
        CASE
          WHEN "ba_reviews_csv"."aircraft" IN (
            '777',
            '777-300 and A320',
            '787',
            'A19',
            'A219',
            'A230',
            'A318',
            'A319 / A380 / Boeing 737',
            'A319 / Boeing 747',
            'A319 / Boeing 747-400',
            'A319 / Boeing 777',
            'A319 / Boeing 787-8',
            'A319 / Boeing 787-9',
            'A319 / Boeing 789',
            'A319 / Boeing777',
            'A319/320',
            'A319/A320',
            'A320 / Boeing 747-400',
            'A320 / Boeing 767',
            'A320 / Boeing 777',
            'A320 / Boeing 777-200',
            'A320 / Boeing 787',
            'A320 / Boeing 787-9',
            'A320 A350',
            'A320 Finnair',
            'A320 neo',
            'A320 Neo',
            'A320-200',
            'A320-233',
            'A320, A380',
            'A320, Boeing 787',
            'A320/319',
            'A320/A319',
            'A320/B788',
            'A320neo',
            'A320Neo',
            'A320NEO',
            'A321 / Boeing 747-400',
            'A321 / Boeing 777',
            'A321 / Boeing 777-300',
            'A321 / Boeing 787-9',
            'A321 neo',
            'A321 Neo',
            'A321-200',
            'A321-neo',
            'A321neo',
            'A321Neo',
            'A321NEO',
            'A322',
            'A330',
            'A340-300',
            'A340-300, A320',
            'A350',
            'A350-1000',
            'A380 / A319',
            'A380 / A320',
            'A380 / Boeing 747-400',
            'A380 / Boeing 777',
            'A380 and 747',
            'A380 and Boeing 747',
            'A380 and Boeing 767',
            'A380 and Boeing 777',
            'A380-800',
            'A380/A320',
            'Airbus A32',
            'Airbus A320',
            'B737-400 / A380 / A319',
            'B747-400',
            'B747-400 in retro',
            'B777',
            'B777-200',
            'B777-300ER / A320 / A380',
            'Boeing 737',
            'Boeing 737 800',
            'Boeing 737-800',
            'Boeing 744',
            'Boeing 747 / 777',
            'Boeing 747 / A320',
            'Boeing 747 / A380',
            'Boeing 747 & A319',
            'Boeing 747 400',
            'Boeing 747 and Boeing 777',
            'Boeing 747-400 / 777',
            'Boeing 747-400 / 777-200',
            'Boeing 747-400 / A319',
            'Boeing 747-400 / A320',
            'Boeing 747-400 / A380',
            'Boeing 747-400 /A380',
            'Boeing 747-400 & A320/321',
            'Boeing 757',
            'Boeing 767',
            'Boeing 767-300',
            'Boeing 767, A319',
            'Boeing 777',
            'Boeing 777 - 200',
            'Boeing 777 -200',
            'Boeing 777 / 747',
            'Boeing 777 / A320',
            'Boeing 777 / A380',
            'Boeing 777 200',
            'Boeing 777 200/300',
            'Boeing 777 and Boeing 787',
            'Boeing 777-200 / 747-400',
            'Boeing 777-200 / 787-9 / A319/ 320',
            'Boeing 777-200 and A319',
            'Boeing 777-200 ER',
            'Boeing 777-200/300',
            'Boeing 777-200ER',
            'Boeing 777-236 ER',
            'Boeing 777-300',
            'Boeing 777-300 / A380',
            'Boeing 777-300ER',
            'Boeing 777-300ER / A320',
            'Boeing 787 / A320',
            'Boeing 787 Dreamliner',
            'Boeing 787-10',
            'Boeing 787-8',
            'Boeing 787-8 / 787-9',
            'Boeing 787-800',
            'Boeing 787-9',
            'Boeing 787-9 / 777',
            'Boeing 787-9 / A319',
            'Boeing 787-9 / A380-800',
            'Boeing 787-9, A320-200',
            'Boeing 787-9, A380',
            'Boeing 787-900',
            'Boeing 787(9)',
            'Boieng 777-200',
            'Dreamliner',
            'E-190',
            'E170 / A319',
            'E190',
            'EMB190',
            'Embraer',
            'Embraer 170',
            'Embraer 190',
            'Embraer 195',
            'Embraer-190',
            'SAAB 2000',
            'Various'
          )
          THEN 'Various'
          ELSE "ba_reviews_csv"."aircraft"
        END
      )
    )
  )
  AND (
    CAST($f_none_continent_nk_all AS BOOLEAN)
    OR "ba_reviews_csv"."place" IN (
      SELECT
        "countries_csv"."Country"
      FROM "countries_csv"
      WHERE
        ARRAY_CONTAINS(CAST($f_none_continent_nk_values AS TEXT[]), "countries_csv"."Continent")
    )
  )
  AND (
    CAST($f_none_seat_type_nk_all AS BOOLEAN)
    OR ARRAY_CONTAINS(CAST($f_none_seat_type_nk_values AS TEXT[]), "ba_reviews_csv"."seat_type")
  )
  AND (
    CAST($f_none_traveller_type_nk_all AS BOOLEAN)
    OR ARRAY_CONTAINS(
      CAST($f_none_traveller_type_nk_values AS TEXT[]),
      "ba_reviews_csv"."traveller_type"
    )
  )
  AND (
    CAST($f_tmn_date_qk_all AS BOOLEAN)
    OR (
      NOT CAST(DATE_TRUNC('MONTH', "ba_reviews_csv"."date") AS DATE) IS NULL
      AND (
        (
          CAST($f_tmn_date_qk_min AS DATE) IS NULL
          OR CAST(DATE_TRUNC('MONTH', "ba_reviews_csv"."date") AS DATE) >= CAST($f_tmn_date_qk_min AS DATE)
        )
        AND (
          CAST($f_tmn_date_qk_max AS DATE) IS NULL
          OR CAST(DATE_TRUNC('MONTH', "ba_reviews_csv"."date") AS DATE) <= CAST($f_tmn_date_qk_max AS DATE)
        )
      )
    )
  )
  AND (
    NOT CAST($a_action3_809d254237f0479284dabc1762a343db_active AS BOOLEAN)
    OR ARRAY_CONTAINS(
      CAST($a_action3_809d254237f0479284dabc1762a343db_values AS TEXT[]),
      (
        CASE
          WHEN "ba_reviews_csv"."aircraft" IN (
            '777',
            '777-300 and A320',
            '787',
            'A19',
            'A219',
            'A230',
            'A318',
            'A319 / A380 / Boeing 737',
            'A319 / Boeing 747',
            'A319 / Boeing 747-400',
            'A319 / Boeing 777',
            'A319 / Boeing 787-8',
            'A319 / Boeing 787-9',
            'A319 / Boeing 789',
            'A319 / Boeing777',
            'A319/320',
            'A319/A320',
            'A320 / Boeing 747-400',
            'A320 / Boeing 767',
            'A320 / Boeing 777',
            'A320 / Boeing 777-200',
            'A320 / Boeing 787',
            'A320 / Boeing 787-9',
            'A320 A350',
            'A320 Finnair',
            'A320 neo',
            'A320 Neo',
            'A320-200',
            'A320-233',
            'A320, A380',
            'A320, Boeing 787',
            'A320/319',
            'A320/A319',
            'A320/B788',
            'A320neo',
            'A320Neo',
            'A320NEO',
            'A321 / Boeing 747-400',
            'A321 / Boeing 777',
            'A321 / Boeing 777-300',
            'A321 / Boeing 787-9',
            'A321 neo',
            'A321 Neo',
            'A321-200',
            'A321-neo',
            'A321neo',
            'A321Neo',
            'A321NEO',
            'A322',
            'A330',
            'A340-300',
            'A340-300, A320',
            'A350',
            'A350-1000',
            'A380 / A319',
            'A380 / A320',
            'A380 / Boeing 747-400',
            'A380 / Boeing 777',
            'A380 and 747',
            'A380 and Boeing 747',
            'A380 and Boeing 767',
            'A380 and Boeing 777',
            'A380-800',
            'A380/A320',
            'Airbus A32',
            'Airbus A320',
            'B737-400 / A380 / A319',
            'B747-400',
            'B747-400 in retro',
            'B777',
            'B777-200',
            'B777-300ER / A320 / A380',
            'Boeing 737',
            'Boeing 737 800',
            'Boeing 737-800',
            'Boeing 744',
            'Boeing 747 / 777',
            'Boeing 747 / A320',
            'Boeing 747 / A380',
            'Boeing 747 & A319',
            'Boeing 747 400',
            'Boeing 747 and Boeing 777',
            'Boeing 747-400 / 777',
            'Boeing 747-400 / 777-200',
            'Boeing 747-400 / A319',
            'Boeing 747-400 / A320',
            'Boeing 747-400 / A380',
            'Boeing 747-400 /A380',
            'Boeing 747-400 & A320/321',
            'Boeing 757',
            'Boeing 767',
            'Boeing 767-300',
            'Boeing 767, A319',
            'Boeing 777',
            'Boeing 777 - 200',
            'Boeing 777 -200',
            'Boeing 777 / 747',
            'Boeing 777 / A320',
            'Boeing 777 / A380',
            'Boeing 777 200',
            'Boeing 777 200/300',
            'Boeing 777 and Boeing 787',
            'Boeing 777-200 / 747-400',
            'Boeing 777-200 / 787-9 / A319/ 320',
            'Boeing 777-200 and A319',
            'Boeing 777-200 ER',
            'Boeing 777-200/300',
            'Boeing 777-200ER',
            'Boeing 777-236 ER',
            'Boeing 777-300',
            'Boeing 777-300 / A380',
            'Boeing 777-300ER',
            'Boeing 777-300ER / A320',
            'Boeing 787 / A320',
            'Boeing 787 Dreamliner',
            'Boeing 787-10',
            'Boeing 787-8',
            'Boeing 787-8 / 787-9',
            'Boeing 787-800',
            'Boeing 787-9',
            'Boeing 787-9 / 777',
            'Boeing 787-9 / A319',
            'Boeing 787-9 / A380-800',
            'Boeing 787-9, A320-200',
            'Boeing 787-9, A380',
            'Boeing 787-900',
            'Boeing 787(9)',
            'Boieng 777-200',
            'Dreamliner',
            'E-190',
            'E170 / A319',
            'E190',
            'EMB190',
            'Embraer',
            'Embraer 170',
            'Embraer 190',
            'Embraer 195',
            'Embraer-190',
            'SAAB 2000',
            'Various'
          )
          THEN 'Various'
          ELSE "ba_reviews_csv"."aircraft"
        END
      )
    )
  )
  AND (
    NOT CAST($a_action1_d25cc4d590c54a01b6cde1855bcab3eb_active AS BOOLEAN)
    OR ARRAY_CONTAINS(
      CAST($a_action1_d25cc4d590c54a01b6cde1855bcab3eb_values AS DATE[]),
      CAST(DATE_TRUNC('MONTH', "ba_reviews_csv"."date") AS DATE)
    )
  )
  AND (
    NOT CAST($a_action2_60af29553d0e48678329f444bea25d5c_active AS BOOLEAN)
    OR ARRAY_CONTAINS(
      CAST($a_action2_60af29553d0e48678329f444bea25d5c_values AS TEXT[]),
      "ba_reviews_csv"."place"
    )
  )
```

