"""Profiles a CSV export of F&O run telemetry and prints the numbers as JSON.

Read-only: it reads one CSV file and prints to the screen. It never writes
files and never connects to anything.

    python3 profile_telemetry.py runs.csv
    python3 profile_telemetry.py runs.csv --time timestamp --duration durationMs --records recordsProcessed
    python3 profile_telemetry.py runs.csv --group jobDescription

Columns are found by name if you don't name them. The output says which
columns it used, so check them. Durations stay in the unit of the file
(the output names the unit when the column name gives it away).

What it prints: row count, time range, p50/p95/max duration, time per
record, a per-day trend, the start of the period against the end (and how
much of the change comes from volume and how much from time per record),
the correlation between duration and volume, the most likely change point
in time per record (best split of the daily series into a "before" mean
and an "after" mean), counts of failures, throttled runs and retries when
those columns exist, and a one-line mechanical reading of the pattern. The
reading is a starting point for the analyst, not a conclusion.

Rising total time with flat time per record is growth. Rising time per
record is a slowdown.

Needs Python 3.9 or later, standard library only.
"""

import argparse
import csv
import json
import math
import re
import sys
from collections import OrderedDict
from datetime import datetime, timezone

TIME_NAMES = ["timestamp", "timestamputc", "starttime", "startdatetime", "start", "startedat",
              "executedat", "createddatetime", "datetime", "time", "date", "runstart"]
DURATION_NAMES = ["durationms", "durationmilliseconds", "duration", "durationseconds", "durationsec",
                  "durations", "elapsedms", "elapsed", "elapsedseconds", "executiontime",
                  "executiontimems", "runtime", "runtimems"]
RECORD_NAMES = ["recordsprocessed", "records", "recordcount", "rowsprocessed", "rows", "rowcount",
                "linesprocessed", "lines", "itemcount", "items", "volume", "documents", "count"]
GROUP_HINTS = ["jobdescription", "jobname", "job", "classname", "operationname", "name", "process"]
NOT_RECORDS = ("retr", "throttl", "error", "fail", "duration", "elapsed", "time", "id")
SUCCESS_VALUES = {"success", "succeeded", "ended", "finished", "completed", "complete", "ok", "true", "200"}
FAILURE_WORDS = ("error", "fail", "cancel", "exception", "abort", "timeout")
TRUE_VALUES = {"true", "yes", "y", "1"}

MIN_SEGMENT = 3          # days on each side of a change point
STEP_PCT = 15.0          # smallest change in time per record we call a step
STEP_SEPARATION = 3.0    # the step must be this many times the day-to-day noise
GROWTH_PCT = 10.0        # volume change over the period we call growth
DRIFT_PCT = 15.0         # gradual change in time per record we call drift
EDGE_DAYS = 3            # days averaged at each end when comparing start and end


def norm(name):
    return re.sub(r"[^a-z0-9]", "", name.lower())


def pick(columns, wanted, exact, contains, exclude=()):
    """Returns the column the user named, or the best match by name."""
    if wanted:
        if wanted not in columns:
            sys.exit(f"Column {wanted!r} is not in the file. Columns: {', '.join(columns)}")
        return wanted
    by_norm = {norm(c): c for c in columns}
    for name in exact:
        if name in by_norm:
            return by_norm[name]
    for column in columns:
        n = norm(column)
        if any(word in n for word in contains) and not any(word in n for word in exclude):
            return column
    return None


def duration_unit(column):
    n = norm(column or "")
    if n.endswith("ms") or "milli" in n:
        return "ms"
    if "sec" in n:
        return "s"
    if "min" in n:
        return "min"
    return "unknown"


def parse_time(text):
    text = (text or "").strip()
    if not text:
        return None
    iso = text.replace("Z", "+00:00").replace(" ", "T", 1) if "T" not in text else text.replace("Z", "+00:00")
    iso = re.sub(r"(\.\d{6})\d+", r"\1", iso)  # KQL exports can have 7 fraction digits
    try:
        value = datetime.fromisoformat(iso)
    except ValueError:
        value = None
        for fmt in ("%d/%m/%Y %H:%M:%S", "%d/%m/%Y %H:%M", "%d/%m/%Y", "%m/%d/%Y %I:%M:%S %p",
                    "%d.%m.%Y %H:%M:%S", "%d.%m.%Y"):
            try:
                value = datetime.strptime(text, fmt)
                break
            except ValueError:
                continue
        if value is None:
            return None
    if value.tzinfo is not None:
        value = value.astimezone(timezone.utc).replace(tzinfo=None)
    return value


DECIMAL_COMMA = False  # set in main() for semicolon files, where 1,5 means one and a half


def number(text):
    text = str(text).strip()
    if DECIMAL_COMMA:
        text = text.replace(".", "").replace(",", ".")
    else:
        text = text.replace(",", "")
    try:
        return float(text)
    except (TypeError, ValueError):
        return None


def percentile(values, pct):
    """Linear interpolation between closest ranks (same as Excel PERCENTILE.INC)."""
    if not values:
        return None
    ordered = sorted(values)
    rank = (len(ordered) - 1) * pct / 100.0
    low, high = math.floor(rank), math.ceil(rank)
    return ordered[low] + (ordered[high] - ordered[low]) * (rank - low)


def pearson(xs, ys):
    n = len(xs)
    if n < 3:
        return None
    mx, my = sum(xs) / n, sum(ys) / n
    sxx = sum((x - mx) ** 2 for x in xs)
    syy = sum((y - my) ** 2 for y in ys)
    if sxx == 0 or syy == 0:
        return None
    return sum((x - mx) * (y - my) for x, y in zip(xs, ys)) / math.sqrt(sxx * syy)


def edge_change_pct(values):
    """Mean of the last few days against the mean of the first few, in percent."""
    k = min(EDGE_DAYS, len(values) // 3)
    if k < 1:
        return None
    first, last = sum(values[:k]) / k, sum(values[-k:]) / k
    return (last - first) / first * 100.0 if first else None


def split_change(series, daily):
    """Splits the change in duration per run into a volume part and a time-per-record part.

    Compares the first few days with the last few. duration factor =
    volume factor x time-per-record factor, so the share of the change that
    comes from volume is log(volume factor) / log(duration factor).
    """
    k = min(EDGE_DAYS, len(series) // 3)
    if k < 1:
        return None

    def totals(part):
        days = [daily[t["date"]] for t in part]
        runs = sum(d["volume_runs"] for d in days)
        return sum(d["volume_duration"] for d in days), sum(d["records"] for d in days), runs

    d1, v1, n1 = totals(series[:k])
    d2, v2, n2 = totals(series[-k:])
    if not (d1 and v1 and n1 and n2):
        return None
    dur_f = (d2 / n2) / (d1 / n1)
    vol_f = (v2 / n2) / (v1 / n1)
    rec_f = (d2 / v2) / (d1 / v1)
    out = OrderedDict([
        ("compares", f"the first {k} days with the last {k} days"),
        ("duration_per_run_first", r(d1 / n1)), ("duration_per_run_last", r(d2 / n2)),
        ("records_per_run_first", r(v1 / n1, 0)), ("records_per_run_last", r(v2 / n2, 0)),
        ("per_record_first", r(d1 / v1, 3)), ("per_record_last", r(d2 / v2, 3)),
        ("duration_change_pct", r((dur_f - 1) * 100)),
        ("records_change_pct", r((vol_f - 1) * 100)),
        ("per_record_change_pct", r((rec_f - 1) * 100)),
        ("duration_factor", r(dur_f, 2)), ("volume_factor", r(vol_f, 2)), ("per_record_factor", r(rec_f, 2)),
    ])
    if dur_f > 1.05 and vol_f > 0 and rec_f > 0:
        share = math.log(vol_f) / math.log(dur_f) * 100
        out["share_of_increase_from_volume_pct"] = r(max(0.0, min(100.0, share)), 0)
        out["share_of_increase_from_per_record_pct"] = r(100 - max(0.0, min(100.0, share)), 0)
    return out


def change_point(days, values):
    """Best split of the series into two flat segments (least squared error)."""
    n = len(values)
    if n < 2 * MIN_SEGMENT:
        return None
    best = None
    for k in range(MIN_SEGMENT, n - MIN_SEGMENT + 1):
        left, right = values[:k], values[k:]
        ml, mr = sum(left) / len(left), sum(right) / len(right)
        sse = sum((v - ml) ** 2 for v in left) + sum((v - mr) ** 2 for v in right)
        if best is None or sse < best[0]:
            best = (sse, k, ml, mr)
    sse, k, before, after = best
    noise = math.sqrt(sse / max(n - 2, 1))
    change = (after - before) / before * 100.0 if before else None
    separation = abs(after - before) / noise if noise > 0 else float("inf")
    significant = change is not None and abs(change) >= STEP_PCT and separation >= STEP_SEPARATION
    return OrderedDict([
        ("first_day_after", days[k]),
        ("last_day_before", days[k - 1]),
        ("days_before", k),
        ("days_after", n - k),
        ("per_record_before", round(before, 3)),
        ("per_record_after", round(after, 3)),
        ("change_pct", round(change, 1) if change is not None else None),
        ("separation", round(separation, 1) if separation != float("inf") else "inf"),
        ("significant", significant),
        ("_index", k),
    ])


def is_true(value):
    text = str(value or "").strip().lower()
    if text in TRUE_VALUES:
        return True
    n = number(text)
    return n is not None and n > 0


def is_failure(value):
    text = str(value or "").strip().lower()
    return bool(text) and text not in SUCCESS_VALUES and any(w in text for w in FAILURE_WORDS)


def r(value, digits=1):
    return None if value is None else round(value, digits)


def profile(rows, cols, unit):
    notes = []
    time_col, dur_col, rec_col = cols["time"], cols["duration"], cols["records"]
    result_col, throttle_col, retry_col = cols["result"], cols["throttled"], cols["retries"]

    parsed, bad_time, bad_duration = [], 0, 0
    for row in rows:
        when = parse_time(row.get(time_col)) if time_col else None
        duration = number(row.get(dur_col)) if dur_col else None
        if time_col and when is None:
            bad_time += 1
            continue
        if duration is None:
            bad_duration += 1
            continue
        records = number(row.get(rec_col)) if rec_col else None
        parsed.append((when, duration, records, row))
    if bad_time:
        notes.append(f"{bad_time} rows skipped: timestamp could not be read")
    if bad_duration:
        notes.append(f"{bad_duration} rows skipped: duration missing or not a number")
    if not parsed:
        return OrderedDict([("rows", 0), ("notes", notes + ["no usable rows"])])
    if time_col:
        parsed.sort(key=lambda p: p[0])

    durations = [p[1] for p in parsed]
    out = OrderedDict()
    out["rows"] = len(parsed)
    if time_col:
        first, last = parsed[0][0], parsed[-1][0]
        out["time_range"] = OrderedDict([
            ("first", first.isoformat()), ("last", last.isoformat()),
            ("days_covered", (last.date() - first.date()).days + 1),
            ("note", "times with a time zone in the file are shown in UTC"),
        ])
    out["duration"] = OrderedDict([
        ("unit", unit), ("min", r(min(durations))), ("p50", r(percentile(durations, 50))),
        ("p95", r(percentile(durations, 95))), ("max", r(max(durations))),
        ("mean", r(sum(durations) / len(durations))),
    ])

    with_volume = [p for p in parsed if p[2] is not None and p[2] > 0]
    if rec_col:
        skipped = len(parsed) - len(with_volume)
        if skipped:
            notes.append(f"{skipped} rows have no record count above 0 and are left out of time per record")
        if with_volume:
            vols = [p[2] for p in with_volume]
            per = [p[1] / p[2] for p in with_volume]
            out["records"] = OrderedDict([
                ("total", r(sum(vols), 0)), ("min", r(min(vols), 0)),
                ("p50", r(percentile(vols, 50), 0)), ("max", r(max(vols), 0)),
            ])
            out["per_record"] = OrderedDict([
                ("unit", f"{unit} per record"),
                ("overall", r(sum(p[1] for p in with_volume) / sum(vols), 3)),
                ("min", r(min(per), 3)), ("p50", r(percentile(per, 50), 3)), ("max", r(max(per), 3)),
            ])
            corr = pearson([p[1] for p in with_volume], vols)
            out["correlation_duration_vs_records"] = r(corr, 3)
    else:
        notes.append("no record count column found: time per record and growth checks are skipped")

    daily = OrderedDict()
    if time_col:
        for when, duration, records, row in parsed:
            day = daily.setdefault(when.date().isoformat(), {
                "runs": 0, "duration": 0.0, "records": 0.0, "volume_runs": 0,
                "volume_duration": 0.0, "throttled": 0, "retries": 0.0, "failures": 0})
            day["runs"] += 1
            day["duration"] += duration
            if records is not None and records > 0:
                day["records"] += records
                day["volume_duration"] += duration
                day["volume_runs"] += 1
            if throttle_col and is_true(row.get(throttle_col)):
                day["throttled"] += 1
            if retry_col:
                day["retries"] += number(row.get(retry_col)) or 0
            if result_col and is_failure(row.get(result_col)):
                day["failures"] += 1
        trend = []
        for date, d in daily.items():
            item = OrderedDict([("date", date), ("runs", d["runs"]), ("duration_total", r(d["duration"]))])
            if rec_col:
                item["records_total"] = r(d["records"], 0)
                item["per_record"] = r(d["volume_duration"] / d["records"], 3) if d["records"] else None
            if throttle_col:
                item["throttled_runs"] = d["throttled"]
            if retry_col:
                item["retries"] = r(d["retries"], 0)
            if result_col:
                item["failures"] = d["failures"]
            trend.append(item)
        out["daily"] = trend

        series = [t for t in trend if rec_col and t.get("per_record") is not None]
        if rec_col and series:
            days = [t["date"] for t in series]
            per_day = [t["per_record"] for t in series]
            vol_day = [t["records_total"] / daily[t["date"]]["volume_runs"] for t in series]
            out["trend"] = split_change(series, daily)
            cp = change_point(days, per_day)
            if cp is None:
                notes.append(f"change point needs at least {2 * MIN_SEGMENT} days with volume; found {len(series)}")
            else:
                k = cp.pop("_index")
                before_vol, after_vol = vol_day[:k], vol_day[k:]
                cp["records_per_run_before"] = r(sum(before_vol) / len(before_vol), 0)
                cp["records_per_run_after"] = r(sum(after_vol) / len(after_vol), 0)
                cp["per_record_change_before_pct"] = r(edge_change_pct(per_day[:k]))
                cp["per_record_change_after_pct"] = r(edge_change_pct(per_day[k:]))
                if throttle_col or retry_col or result_col:
                    split = OrderedDict()
                    for label, part in (("before", series[:k]), ("after", series[k:])):
                        counts = OrderedDict()
                        if throttle_col:
                            counts["throttled_runs"] = sum(t["throttled_runs"] for t in part)
                        if retry_col:
                            counts["retries"] = r(sum(t["retries"] for t in part), 0)
                        if result_col:
                            counts["failures"] = sum(t["failures"] for t in part)
                        counts["runs"] = sum(t["runs"] for t in part)
                        split[label] = counts
                    cp["flags_before_and_after"] = split
                out["change_point"] = cp
            out["pattern"] = reading(out.get("trend"), out.get("change_point"))

    flags = OrderedDict()
    if result_col:
        values = OrderedDict()
        for p in parsed:
            key = str(p[3].get(result_col, "")).strip() or "(blank)"
            values[key] = values.get(key, 0) + 1
        flags["result_values"] = values
        flags["failures"] = sum(1 for p in parsed if is_failure(p[3].get(result_col)))
    if throttle_col:
        flags["throttled_runs"] = sum(1 for p in parsed if is_true(p[3].get(throttle_col)))
    if retry_col:
        retries = [number(p[3].get(retry_col)) or 0 for p in parsed]
        flags["retries_total"] = r(sum(retries), 0)
        flags["runs_with_retries"] = sum(1 for x in retries if x > 0)
    if flags:
        out["flags"] = flags
    out["notes"] = notes
    return out


def reading(trend, cp):
    """A one-line mechanical reading. The analyst must check it against the numbers."""
    if not trend:
        return "not enough data for a reading"
    grew = (trend["records_change_pct"] or 0) >= GROWTH_PCT
    if cp and cp["significant"]:
        direction = "up" if cp["change_pct"] > 0 else "down"
        text = (f"step {direction}: time per record moved from {cp['per_record_before']} to "
                f"{cp['per_record_after']} ({cp['change_pct']:+.1f}%) starting {cp['first_day_after']}")
        if direction == "up":
            text = "slowdown, " + text
        if grew:
            text += f"; volume also grew {trend['records_change_pct']:.0f}% over the period (growth)"
        share = trend.get("share_of_increase_from_volume_pct")
        if share is not None:
            text += f"; about {share:.0f}% of the rise in duration per run comes from volume"
        return text
    drift = trend["per_record_change_pct"] or 0
    if drift >= DRIFT_PCT:
        return f"gradual slowdown: time per record rose about {drift:.0f}% over the period with no single step"
    if grew:
        return (f"growth: volume rose about {trend['records_change_pct']:.0f}% while time per record "
                f"stayed flat ({drift:+.0f}%)")
    return "no clear change in volume or time per record"


def main():
    parser = argparse.ArgumentParser(description="Profile F&O run telemetry from a CSV file (read-only).")
    parser.add_argument("csv", help="CSV file with one row per run, request or task")
    parser.add_argument("--time", help="timestamp column")
    parser.add_argument("--duration", help="duration column")
    parser.add_argument("--records", help="record count (volume) column")
    parser.add_argument("--group", help="profile each value of this column separately, for example the job name")
    parser.add_argument("--unit", help="duration unit if the column name doesn't say (ms, s or min)")
    args = parser.parse_args()

    with open(args.csv, newline="", encoding="utf-8-sig") as handle:
        sample = handle.read(4096)
        handle.seek(0)
        try:
            dialect = csv.Sniffer().sniff(sample, delimiters=",;\t")
        except csv.Error:
            dialect = csv.excel
        reader = csv.DictReader(handle, dialect=dialect)
        columns = reader.fieldnames or []
        rows = list(reader)
    global DECIMAL_COMMA
    DECIMAL_COMMA = dialect.delimiter == ";"

    cols = OrderedDict()
    cols["time"] = pick(columns, args.time, TIME_NAMES, ("time", "date"), ("duration", "elapsed", "runtime", "execution"))
    cols["duration"] = pick(columns, args.duration, DURATION_NAMES, ("duration", "elapsed"))
    cols["records"] = pick(columns, args.records, RECORD_NAMES, ("record", "rows", "lines"), NOT_RECORDS)
    cols["group"] = pick(columns, args.group, [], ()) if args.group else None
    cols["result"] = pick(columns, None, ["result", "status", "outcome", "state", "resultcode"], ())
    cols["throttled"] = pick(columns, None, [], ("throttl",))
    cols["retries"] = pick(columns, None, [], ("retr",))
    if not cols["duration"]:
        sys.exit("No duration column found. Name it with --duration. Columns: " + ", ".join(columns))

    unit = args.unit or duration_unit(cols["duration"])
    output = OrderedDict([("file", args.csv), ("columns_used", cols), ("all_columns", columns)])
    if DECIMAL_COMMA:
        output["number_format"] = "semicolon file: comma read as the decimal mark"
    if cols["group"]:
        groups = OrderedDict()
        for row in rows:
            groups.setdefault(row.get(cols["group"], ""), []).append(row)
        output["groups"] = OrderedDict((name, profile(part, cols, unit)) for name, part in groups.items())
    else:
        output.update(profile(rows, cols, unit))
        for column in columns:
            if norm(column) in GROUP_HINTS:
                distinct = {row.get(column, "") for row in rows}
                if len(distinct) > 1:
                    output["notes"].append(
                        f"column {column!r} has {len(distinct)} different values; "
                        f"consider --group {column} so different jobs aren't mixed")
    print(json.dumps(output, indent=2))


if __name__ == "__main__":
    main()
