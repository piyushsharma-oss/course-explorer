# Course Explorer (IIT Bombay)

A single-page explorer for this semester's running courses at IIT Bombay, with grade history
(share of 9+ grades, average, distribution) from ASC grading statistics, prerequisites,
registration restrictions, course tags, C-MInDS minor baskets, instructor pages and a
clash-aware timetable planner.

Open `index.html` — everything is inline, no server needed.

## Rebuilding
`build.py` merges the scraped ASC data into `template.html`:

    python3 build.py courses.json grades.json

It also reads `prereq.json`, `restrictions.json` and `cminds.json` from this folder if present.
