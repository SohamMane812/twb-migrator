Place the British Airways source files here, under exactly these names:

    ba_reviews.csv
    Countries.csv

They are referenced by "British Airways Reviews.twb" but are NOT part of this project.
Until they are present, every British Airways query returns a structured
"missing_data_source" error. Nothing is ever fabricated.

Dates are parsed with the workbook's locale (en_GB: day first, e.g. 05/03/2016 = 5 March 2016)
unless every value is ISO (2016-03-05). To force a format, set "date_format" for the workbook
in backend_config.json (e.g. "%d/%m/%Y").
