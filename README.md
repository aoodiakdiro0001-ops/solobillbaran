# SoloBillBaran

Local-first freelancer time tracker and printable HTML invoice generator.
Zero external dependencies. Zero monthly SaaS fees. Python 3.10+ stdlib only (SQLite).

## Features
- Local SQLite time logging (billable and non-billable)
- Client-level unbilled vs billed summaries
- Self-contained, print-ready HTML invoice generator with tax, currency, and HTML escaping
- Optional --mark-billed lock so entries are never double-invoiced
- CSV export for accounting and spreadsheets

## Usage
    python3 solobillbaran.py log --client "Acme" --project "API" --hours 2.5 --rate 80 --note "Endpoints"
    python3 solobillbaran.py summary
    python3 solobillbaran.py invoice --client "Acme" --out inv-001.html --from-name "Your Studio" --tax-pct 0 --mark-billed
    python3 solobillbaran.py export --out timesheet.csv

## Tests
    python3 -m unittest discover -s tests -v

## License
MIT License - Baran Avisat (2027)
