#!/usr/bin/env python3
"""SoloBillBaran v1.0 - Local-first freelancer time tracker & HTML invoice generator.
Zero external dependencies. Zero SaaS fees. Python 3.10+ stdlib only (SQLite).
"""
from __future__ import annotations

import argparse
import csv
import datetime as dt
import html
import json
import sqlite3
from pathlib import Path
from typing import Any

DEFAULT_DB_PATH = Path.home() / ".solobillbaran" / "solobill.db"


def get_conn(db_path: Path = DEFAULT_DB_PATH) -> sqlite3.Connection:
    db_path.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(str(db_path))
    conn.row_factory = sqlite3.Row
    conn.execute(
        """
        CREATE TABLE IF NOT EXISTS entries (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            work_date TEXT NOT NULL,
            client TEXT NOT NULL,
            project TEXT NOT NULL,
            note TEXT NOT NULL,
            hours REAL NOT NULL,
            rate REAL NOT NULL,
            billable INTEGER NOT NULL DEFAULT 1,
            invoice_no TEXT
        )
        """
    )
    conn.commit()
    return conn


def add_entry(
    conn: sqlite3.Connection,
    client: str,
    project: str,
    hours: float,
    rate: float,
    note: str = "",
    work_date: str | None = None,
    billable: bool = True,
) -> int:
    if hours <= 0:
        raise ValueError("hours must be > 0")
    if rate < 0:
        raise ValueError("rate must be >= 0")
    day = work_date or dt.date.today().isoformat()
    cur = conn.execute(
        """
        INSERT INTO entries (work_date, client, project, note, hours, rate, billable, invoice_no)
        VALUES (?, ?, ?, ?, ?, ?, ?, NULL)
        """,
        (day, client.strip(), project.strip(), note.strip(), float(hours), float(rate), 1 if billable else 0),
    )
    conn.commit()
    return int(cur.lastrowid)


def fetch_entries(
    conn: sqlite3.Connection,
    client: str | None = None,
    unbilled_only: bool = False,
) -> list[dict[str, Any]]:
    clauses: list[str] = []
    params: list[Any] = []
    if client:
        clauses.append("LOWER(client) = LOWER(?)")
        params.append(client.strip())
    if unbilled_only:
        clauses.append("billable = 1 AND invoice_no IS NULL")
    where = f"WHERE {' AND '.join(clauses)}" if clauses else ""
    rows = conn.execute(
        f"SELECT * FROM entries {where} ORDER BY work_date ASC, id ASC",
        params,
    ).fetchall()
    return [dict(r) for r in rows]


def summarize(conn: sqlite3.Connection) -> dict[str, dict[str, float]]:
    out: dict[str, dict[str, float]] = {}
    for row in fetch_entries(conn):
        c = row["client"]
        bucket = out.setdefault(
            c,
            {"unbilled_hours": 0.0, "unbilled_amount": 0.0, "billed_hours": 0.0, "billed_amount": 0.0},
        )
        amt = row["hours"] * row["rate"]
        if not row["billable"]:
            continue
        if row["invoice_no"]:
            bucket["billed_hours"] += row["hours"]
            bucket["billed_amount"] += amt
        else:
            bucket["unbilled_hours"] += row["hours"]
            bucket["unbilled_amount"] += amt
    return out


def render_invoice_html(
    client: str,
    entries: list[dict[str, Any]],
    invoice_no: str,
    currency: str = "USD",
    tax_pct: float = 0.0,
    seller_name: str = "Freelancer",
) -> str:
    subtotal = sum(e["hours"] * e["rate"] for e in entries)
    tax = subtotal * (tax_pct / 100.0)
    total = subtotal + tax
    today = dt.date.today().isoformat()

    rows_html = "\n".join(
        f"""<tr>
            <td>{html.escape(e['work_date'])}</td>
            <td>{html.escape(e['project'])}</td>
            <td>{html.escape(e['note'] or '-')}</td>
            <td class="num">{e['hours']:.2f}</td>
            <td class="num">{e['rate']:.2f}</td>
            <td class="num">{e['hours'] * e['rate']:.2f}</td>
        </tr>"""
        for e in entries
    )

    cur_esc = html.escape(currency.upper())
    return f"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8">
<title>Invoice {html.escape(invoice_no)}</title>
<style>
  body {{ font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", sans-serif; color: #111; max-width: 820px; margin: 40px auto; padding: 0 24px; }}
  header {{ display: flex; justify-content: space-between; border-bottom: 2px solid #111; padding-bottom: 16px; margin-bottom: 24px; }}
  h1 {{ margin: 0; font-size: 28px; }}
  .meta {{ color: #444; font-size: 14px; line-height: 1.5; }}
  table {{ width: 100%; border-collapse: collapse; margin-top: 20px; }}
  th, td {{ padding: 10px 8px; border-bottom: 1px solid #ddd; text-align: left; font-size: 14px; }}
  th {{ background: #f5f5f5; }}
  .num {{ text-align: right; font-variant-numeric: tabular-nums; }}
  .totals {{ margin-top: 20px; margin-left: auto; width: 280px; font-size: 15px; }}
  .totals div {{ display: flex; justify-content: space-between; padding: 6px 0; }}
  .grand {{ font-weight: 700; font-size: 18px; border-top: 2px solid #111; margin-top: 6px; padding-top: 10px; }}
  @media print {{ body {{ margin: 0; }} }}
</style>
</head>
<body>
<header>
  <div>
    <h1>INVOICE</h1>
    <div class="meta">From: <strong>{html.escape(seller_name)}</strong></div>
    <div class="meta">Bill To: <strong>{html.escape(client)}</strong></div>
  </div>
  <div class="meta" style="text-align:right;">
    <div>Invoice #: <strong>{html.escape(invoice_no)}</strong></div>
    <div>Issued: {today}</div>
    <div>Currency: {cur_esc}</div>
  </div>
</header>
<table>
  <thead>
    <tr>
      <th>Date</th><th>Project</th><th>Description</th>
      <th class="num">Hours</th><th class="num">Rate</th><th class="num">Amount</th>
    </tr>
  </thead>
  <tbody>
    {rows_html}
  </tbody>
</table>
<div class="totals">
  <div><span>Subtotal</span><span>{subtotal:.2f} {cur_esc}</span></div>
  <div><span>Tax ({tax_pct:.2f}%)</span><span>{tax:.2f} {cur_esc}</span></div>
  <div class="grand"><span>Total</span><span>{total:.2f} {cur_esc}</span></div>
</div>
</body>
</html>
"""


def generate_invoice(
    conn: sqlite3.Connection,
    client: str,
    out_path: Path,
    invoice_no: str,
    currency: str = "USD",
    tax_pct: float = 0.0,
    seller_name: str = "Freelancer",
    mark_billed: bool = False,
) -> dict[str, Any]:
    entries = fetch_entries(conn, client=client, unbilled_only=True)
    if not entries:
        raise ValueError(f"No unbilled billable entries found for client '{client}'.")
    doc = render_invoice_html(
        client=client,
        entries=entries,
        invoice_no=invoice_no,
        currency=currency,
        tax_pct=tax_pct,
        seller_name=seller_name,
    )
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(doc, encoding="utf-8")

    subtotal = round(sum(e["hours"] * e["rate"] for e in entries), 2)
    tax = round(subtotal * (tax_pct / 100.0), 2)
    total = round(subtotal + tax, 2)

    if mark_billed:
        ids = [e["id"] for e in entries]
        placeholders = ",".join("?" for _ in ids)
        conn.execute(
            f"UPDATE entries SET invoice_no = ? WHERE id IN ({placeholders})",
            [invoice_no, *ids],
        )
        conn.commit()

    return {
        "invoice_no": invoice_no,
        "client": client,
        "entries": len(entries),
        "subtotal": subtotal,
        "tax": tax,
        "total": total,
        "currency": currency.upper(),
        "output": str(out_path),
        "marked_billed": mark_billed,
    }


def export_csv(conn: sqlite3.Connection, out_path: Path, client: str | None = None) -> int:
    rows = fetch_entries(conn, client=client)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    cols = ["id", "work_date", "client", "project", "note", "hours", "rate", "amount", "billable", "invoice_no"]
    with out_path.open("w", newline="", encoding="utf-8") as fh:
        writer = csv.DictWriter(fh, fieldnames=cols)
        writer.writeheader()
        for r in rows:
            item = dict(r)
            item["amount"] = round(r["hours"] * r["rate"], 2)
            writer.writerow(item)
    return len(rows)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        prog="solobillbaran",
        description="Local-first freelancer time tracker & printable HTML invoice generator (stdlib only).",
    )
    parser.add_argument("--db", default=str(DEFAULT_DB_PATH), help="SQLite database path.")
    sub = parser.add_subparsers(dest="subcmd", required=True)

    p_log = sub.add_parser("log", help="Log a time entry.")
    p_log.add_argument("--client", required=True)
    p_log.add_argument("--project", required=True)
    p_log.add_argument("--hours", type=float, required=True)
    p_log.add_argument("--rate", type=float, required=True)
    p_log.add_argument("--note", default="")
    p_log.add_argument("--date", default=None, help="YYYY-MM-DD (defaults to today).")
    p_log.add_argument("--non-billable", action="store_true")

    p_list = sub.add_parser("list", help="List time entries.")
    p_list.add_argument("--client", default=None)
    p_list.add_argument("--unbilled", action="store_true")
    p_list.add_argument("--json", action="store_true")

    p_sum = sub.add_parser("summary", help="Show unbilled/billed totals per client.")
    p_sum.add_argument("--json", action="store_true")

    p_inv = sub.add_parser("invoice", help="Generate printable HTML invoice from unbilled entries.")
    p_inv.add_argument("--client", required=True)
    p_inv.add_argument("--out", required=True, help="Output HTML file path.")
    p_inv.add_argument("--invoice-no", default=None)
    p_inv.add_argument("--currency", default="USD")
    p_inv.add_argument("--tax-pct", type=float, default=0.0)
    p_inv.add_argument("--from-name", default="Freelancer")
    p_inv.add_argument("--mark-billed", action="store_true")

    p_exp = sub.add_parser("export", help="Export time entries to CSV.")
    p_exp.add_argument("--out", required=True)
    p_exp.add_argument("--client", default=None)

    args = parser.parse_args(argv)
    conn = get_conn(Path(args.db))
    try:
        if args.subcmd == "log":
            eid = add_entry(
                conn,
                client=args.client,
                project=args.project,
                hours=args.hours,
                rate=args.rate,
                note=args.note,
                work_date=args.date,
                billable=not args.non_billable,
            )
            print(f"Logged entry #{eid}: {args.hours:.2f}h @ {args.rate:.2f} for {args.client}")
            return 0

        if args.subcmd == "list":
            rows = fetch_entries(conn, client=args.client, unbilled_only=args.unbilled)
            if args.json:
                print(json.dumps(rows, indent=2))
            else:
                for r in rows:
                    tag = r["invoice_no"] or ("UNBILLED" if r["billable"] else "NON-BILL")
                    print(f"#{r['id']} {r['work_date']} | {r['client']} / {r['project']} | {r['hours']:.2f}h x {r['rate']:.2f} | {tag}")
            return 0

        if args.subcmd == "summary":
            data = summarize(conn)
            if args.json:
                print(json.dumps(data, indent=2))
            else:
                for c, s in sorted(data.items()):
                    print(f"{c}: unbilled={s['unbilled_hours']:.2f}h ({s['unbilled_amount']:.2f})  billed={s['billed_hours']:.2f}h ({s['billed_amount']:.2f})")
            return 0

        if args.subcmd == "invoice":
            inv_no = args.invoice_no or f"INV-{dt.date.today().strftime('%Y%m%d')}-001"
            meta = generate_invoice(
                conn,
                client=args.client,
                out_path=Path(args.out),
                invoice_no=inv_no,
                currency=args.currency,
                tax_pct=args.tax_pct,
                seller_name=args.from_name,
                mark_billed=args.mark_billed,
            )
            print(json.dumps(meta, indent=2))
            return 0

        if args.subcmd == "export":
            count = export_csv(conn, Path(args.out), client=args.client)
            print(f"Exported {count} row(s) to {args.out}")
            return 0
    finally:
        conn.close()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
