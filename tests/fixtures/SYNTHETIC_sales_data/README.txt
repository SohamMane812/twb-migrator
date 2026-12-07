SYNTHETIC TEST DATA. Hand-written rows used only to check that generated SQL computes
what the hand-calculated expectations in tests/test_query_synthetic.py say. Not British Airways data,
not real data, and not compared with any Tableau output.
  - order 2 has a NO-BREAK SPACE in 'Widget B'; order 5 has a normal space.
  - order 3 'widget a' differs from 'Widget A' only by case.
  - order 6 region 'Atlantis' has no match in regions.csv.
  - order 7 has no order_date.
