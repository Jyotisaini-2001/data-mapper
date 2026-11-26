# Data Mapper

Three components process raw student data into business objects and confidence reports. Uses Python 3.9+ and its standard library.

1. `synthesizer.py`: reads student rows with course and department relations, combines name parts, normalizes whitespace, phones, and email domains, and preserves raw values and source-column provenance. Missing facts remain null; synthesis does not generate fictional data.
2. `mapper.py`: creates `Person` business objects containing `Education` and `Department`. Each mapped field includes its confidence, status, source columns, and reason. Object confidence is the mean of the six field scores.
3. `report_generator.py`: generates a summary, business objects, and fields needing review as JSON, CSV, and plain text.

`pipeline.py` connects these three components. No dashboard or external API is required.

## Run the pipeline

```sh
python3 pipeline.py
```

Output in `output/`:

- `synthesized.json`: normalized records and provenance, with names and contacts masked and raw rows omitted.
- `report.json`: masked business objects, field mappings, confidence evidence, summary, and exceptions.
- `business_objects.csv`: business objects and overall scores.
- `report.txt`: readable summary and review reasons.
- `security_log.json`: row numbers, acceptance/rejection, and reasons without personal values.

Options:

```sh
python3 pipeline.py --database data/students.sqlite --threshold 0.8 --output output
python3 pipeline.py --input data/raw_rows.example.json --output output-example
python3 -m unittest discover -s tests -v
```

JSON input is an array of student row objects with `student_id`, `first_name`, `last_name`, `phone`, `email`, `course_name`, `duration`, and `dept_name`. Optional `course_id` and `dept_id` preserve relationship identifiers. The included example intentionally contains bad and missing values to demonstrate review reports.

## Simple security boundary

The CLI runs `security.validate_rows()` between source loading and synthesis. Only the fields listed above are allowed. Unexpected fields (including passwords), non-object rows, wrong types, control characters, and overlong text cause the entire row to be rejected; other rows continue. IDs must be positive integers or null. Text limits are 100 characters for names and duration, 50 for phones, 254 for email, and 200 for course and department names. Missing values and bad phone/email formats continue to the mapper for quality scoring.

Mapping uses original values in memory. All saved report and synthesis files mask names and emails, and show only the last four phone characters (short numbers are fully masked). Raw rows are not saved. Output files have owner-only read/write permissions on the local POSIX system, including existing files rewritten by the pipeline. The security log records row positions and generic reasons, never input values. Check `security_log.json` or the terminal counts for rejected rows.

Run both commands above to regenerate any existing `output/` and `output-example/` files with masking. Other exports made previously are not changed. This is a local validation and output-protection layer; authentication and encryption have not been added.

## Confidence rules

These are deterministic evidence scores, not AI output or calibrated probabilities:

- **0.95**: explicit mapping, nonempty value, and applicable basic format checks pass.
- **0.60**: only one name part is available.
- **0.00**: missing value or invalid phone/email format.

The default review threshold is **0.80**. A business object needs review if any field falls below the threshold or has missing, invalid, or partial status. A high average cannot hide a bad field. Format checks do not verify that a phone number or email belongs to a person. Invalid source values remain in the mapped output, flagged for review.

## Database setup

Requires Python 3.9 or later. No packages or database server to install.

```sh
cd /Users/jyotisaini/Desktop/learn/data-mapper
python3 setup_db.py
```

The SQLite database is already included. Running the script again keeps existing data and prints record counts and an example student.

## Files

- `data/student_management_project.sql` — original downloaded MySQL script, unchanged.
- `data/students.sqlite` — SQLite copy of the initial sample records.
- `setup_db.py` — import script for this specific sample.

## Source

[Student Management System SQL sample by Arunpandian4598](https://github.com/Arunpandian4598/Student-Management-System/blob/main/student_management_project.sql).

Downloaded on 26 November 2026. SHA-256 of the original file:

`d2eafe41f022aa329866ad4f22f3939b32fba71955081bc301927f8809655e04`

This is a tutorial script, not a plain database backup. We import the ten initial tables and their first seed INSERT statements. Later tutorial updates, deletes, additional inserts, procedures, triggers, views, and queries are skipped. ENUM and auto-increment syntax are adapted for SQLite. The original SQL file remains intact. The importer is specific to this reviewed file, not a general SQL dump importer.

The sample has 10 students, 5 courses, and 5 departments, along with related teaching, enrollment, attendance, marks, fees, and user tables. Passwords in the tutorial users table are sample plaintext values; do not use them for authentication. The upstream file's reuse/license terms have not been verified.

