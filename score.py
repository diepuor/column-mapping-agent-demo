"""Runs one round of tests and compares every saved result with the user's answer key.

One round:            .venv\\Scripts\\python.exe score.py
Score saved results:  .venv\\Scripts\\python.exe score.py --saved

A round runs one engine: the one chosen by model and local_engine in settings.json. It does
3 runs in both modes. Files that are already saved are skipped, so a stopped round can continue.
This is the only file that reads the answer key, and it never writes to it.
"""
import csv
import json
import statistics
import sys

from mapping_agent import BUCKETS, FOLDER, MODES, AgentError, describe_run, load_json, map_file, result_path

FILES = sorted((FOLDER / "samples").glob("*.xlsx"))
# Client D is scored on its own, so it is never averaged into the older files.
FILE_SETS = {
    "FILES A TO C": {path.name for path in FILES if not path.name.startswith("client_d_")},
    "FILE D": {path.name for path in FILES if path.name.startswith("client_d_")},
}
GROUPS = [("0.9 and up", 0.9, 1.01), ("0.7 to 0.9", 0.7, 0.9), ("below 0.7", 0, 0.7)]
RUNS = 3
# Runs are averaged together only when all of these are the same.
MUST_MATCH = ["engine_version", "model_name", "context_size", "local_options", "settings", "instructions_sha256"]
# These differ from file to file, so they are compared only between runs of the same sample file.
MUST_MATCH_PER_FILE = ["file_sha256", "request_sha256"]
MAIN_COLUMNS = ["Runs", "Failed files", "Retries", "Right bucket", "Right field", "Mistakes not flagged", "Total time (s)"]
SPREAD_SCORES = ["Right bucket", "Right field", "Mistakes not flagged", "Unsure flagged", "All flagged"]


def run_round(settings):
    for run_number in range(1, RUNS + 1):
        for mode in MODES:
            chosen = {**settings, "mode": mode}
            run = describe_run(chosen)
            for path in FILES:
                version = run["instructions_version"]
                label = f"{run['engine']} | v{version} | run {run_number} | {mode} | {path.name}"
                # A failed file is skipped too: repeating it until it works would hide the failure.
                if result_path(run["engine"], run["context_size"], mode, run_number, path.name, version).is_file():
                    print(f"{label}: already saved")
                    continue
                result = map_file(path, chosen, run_number=run_number)
                seconds = sum(call["seconds"] for call in result["calls"])
                print(f"{label}: {result['error'] or 'done'} ({len(result['calls'])} calls, {seconds:.1f} s)", flush=True)


def read_saved():
    """Return every saved result as {setup name: {run number: [results]}}."""
    setups = {}
    for path in sorted((FOLDER / "results").glob("*_ctx*/run_*/*.json")):
        setup, run = path.parts[-3], path.parts[-2]
        runs = setups.setdefault(setup, {})
        runs.setdefault(int(run.removeprefix("run_")), []).append(json.loads(path.read_text(encoding="utf-8")))
    return setups


def read_answer_key(names):
    """The answer rows of these sample files. Rows of other files may still be blank."""
    with open(FOLDER / "answer_key_template.csv", encoding="utf-8-sig", newline="") as file:
        rows = [{name: (value or "").strip() for name, value in row.items()} for row in csv.DictReader(file)]
    rows = [row for row in rows if row["source_file"] in names]
    missing = names - {row["source_file"] for row in rows}
    if missing:
        raise AgentError(f"Answer key: there are no rows for {', '.join(sorted(missing))}.")
    for row in rows:
        if row["bucket"] not in BUCKETS or (row["bucket"] == "match" and not row["target_field"]):
            raise AgentError(f"Answer key: check the bucket and target of {row['column_name']} in {row['source_file']}.")
    return rows


def share(right, total):
    return f"{right}/{total} ({right / total:.0%})" if total else "none"


def spread(values):
    return f"{min(values):g} / {max(values):g} / {statistics.mean(values):.1f}"


def score(key_rows, results):
    """Compare one run with the answer key. Return (count, out of how many) for each score."""
    answers = {(result["source_file"], column["column_name"]): column for result in results for column in result["columns"]}
    failed = {result["source_file"] for result in results if result["error"]}
    keys = {(row["source_file"], row["column_name"]) for row in key_rows if row["source_file"] not in failed}
    if keys != set(answers):
        raise AgentError(f"The answer key and the results list different columns: {sorted(keys ^ set(answers))}")

    # A column of a failed file has no answer (None). It counts as wrong, but not as an unflagged mistake.
    pairs = [(row, answers.get((row["source_file"], row["column_name"]))) for row in key_rows]
    bucket_right = [answer is not None and row["bucket"] == answer["bucket"] for row, answer in pairs]
    # The key may suggest a name for a new or custom field; only the target of a match is scored.
    all_right = [ok and (row["bucket"] != "match" or row["target_field"] == answer["target_field"])
                 for ok, (row, answer) in zip(bucket_right, pairs)]
    matches = [ok for ok, (row, _) in zip(all_right, pairs) if row["bucket"] == "match"]
    flagged = [answer is not None and answer["needs_human"] for _, answer in pairs]
    unsure = [flag for flag, (row, _) in zip(flagged, pairs) if row["unsure"].upper() == "Y"]
    not_flagged = [answer is not None and not ok and not flag for ok, flag, (_, answer) in zip(all_right, flagged, pairs)]

    scores = {
        "Right bucket": (sum(bucket_right), len(pairs)),
        "Right field": (sum(matches), len(matches)),
        "Mistakes not flagged": (sum(not_flagged), all_right.count(False)),
        "Unsure flagged": (sum(unsure), len(unsure)),
        "All flagged": (sum(flagged), len(pairs)),
    }
    for name, low, high in GROUPS:
        group = [ok for ok, (_, answer) in zip(all_right, pairs) if answer and low <= answer["confidence"] < high]
        scores[f"Right at {name}"] = (sum(group), len(group))
    return scores


def find_differences(results, ignore=()):
    """Name everything that differs between runs that should be the same."""
    different = [name for name in MUST_MATCH if name not in ignore
                 and len({json.dumps(result.get(name), sort_keys=True) for result in results}) > 1]
    for name in [name for name in MUST_MATCH_PER_FILE if name not in ignore]:
        for file_name in sorted({result["source_file"] for result in results}):
            if len({result.get(name) for result in results if result["source_file"] == file_name}) > 1:
                different.append(f"{name} of {file_name}")
    return different


def summarise(key_rows, runs):
    """Turn the runs of one setup into one table row."""
    names = {row["source_file"] for row in key_rows}
    runs = [[result for result in run if result["source_file"] in names] for run in runs]
    runs = [run for run in runs if run]
    done = [results for results in runs if {result["source_file"] for result in results} == names]
    row = {"Runs": str(len(done))}
    if len(done) < len(runs):
        row["Runs"] += f" (+{len(runs) - len(done)} unfinished)"
    if not done:
        return row
    results = [result for run in done for result in run]
    different = find_differences(results)
    # Without fingerprints nobody can tell whether two runs are the same. Run 0 has none, but it is a single run.
    if len(done) > 1 and any(name not in result for result in results for name in ["instructions_sha256", *MUST_MATCH_PER_FILE]):
        different.append("fingerprints are missing")
    if different:
        return {**row, "Right bucket": "NOT AVERAGED", "Reason": ", ".join(different)}

    # The first call is separate: the engine has not read these instructions yet.
    seconds = [call["seconds"] for result in sorted(results, key=lambda r: r["date"]) for call in result["calls"]]
    row["Failed files"] = f"{sum(bool(result['error']) for result in results)} of {len(results)}"
    row["Retries"] = str(len(seconds) - len(results))
    scores = [score(key_rows, run) for run in done]
    for name in scores[0]:
        counts, totals = zip(*(one[name] for one in scores))
        row[name] = spread(counts) if name in SPREAD_SCORES else share(sum(counts), sum(totals))
    row["Total time (s)"] = spread([round(sum(call["seconds"] for result in run for call in result["calls"]), 1) for run in done])
    row["First call (s)"] = f"{seconds[0]:.1f}"
    row["Middle of other calls (s)"] = f"{statistics.median(seconds[1:]):.1f}" if seconds[1:] else "none"
    return row


def print_table(rows, columns):
    lines = [["Setup", *columns]] + [[setup, *(row.get(name, "-") for name in columns)] for setup, row in rows.items()]
    widths = [max(map(len, cells)) + 2 for cells in zip(*lines)]
    print()
    for line in lines:
        print("".join(cell.ljust(width) for cell, width in zip(line, widths)).rstrip())


def print_scorecard(settings):
    saved = read_saved()
    if not saved:
        raise AgentError("There are no saved results yet.")
    for title, names in FILE_SETS.items():
        # Keep only the results of these files, and the setups and runs that have any.
        chosen = {setup: {number: [r for r in results if r["source_file"] in names] for number, results in runs.items()}
                  for setup, runs in saved.items()}
        chosen = {setup: {number: results for number, results in runs.items() if results} for setup, runs in chosen.items()}
        chosen = {setup: runs for setup, runs in chosen.items() if runs}
        if chosen:
            print(f"\n========== {title} ==========")
            print_file_set(settings, read_answer_key(names), chosen)


def print_version_check(saved):
    """Warn when version 1 and version 2 of a setup differ in more than the instructions."""
    for setup, runs in saved.items():
        base = saved.get(setup.removesuffix("_v2"))
        if not setup.endswith("_v2") or not base:
            continue
        results = [result for part in (base, runs) for number, run in part.items() if number for result in run]
        different = find_differences(results, ignore=("instructions_sha256", "request_sha256"))
        if different:
            print(f"\nWARNING {setup}: besides the instructions, these differ from version 1: {', '.join(different)}")


def print_file_set(settings, key_rows, saved):
    matches = sum(row["bucket"] == "match" for row in key_rows)
    print(f"\nThree numbers in a cell mean lowest / highest / average per run.")
    print(f"Right bucket is out of {len(key_rows)}. Right field is out of {matches} matches. A failed file counts as wrong.")
    for title, is_older in [(f"RUNS 1 TO {RUNS}", False), ("OLDER RUNS (run 0), never mixed into the averages above", True)]:
        setups = {setup: [results for number, results in runs.items() if (number == 0) == is_older] for setup, runs in saved.items()}
        setups = {setup: runs for setup, runs in setups.items() if runs}
        print(f"\n{title}")
        if not is_older:
            print_version_check(saved)
        if not setups:
            print("None saved yet.")
            continue
        rows = {setup: summarise(key_rows, runs) for setup, runs in setups.items()}
        print_table(rows, MAIN_COLUMNS)
        print_table(rows, [name for name in dict.fromkeys(name for row in rows.values() for name in row)
                           if name not in [*MAIN_COLUMNS, "Reason"]])

        for setup, row in rows.items():
            if "Reason" in row:
                print(f"\nNOT AVERAGED {setup}. These differ between runs: {row['Reason']}")
        print("\nCode used (git commit):")
        for setup, runs in setups.items():
            used = [result.get("git_commit", "not recorded") + (" with uncommitted code changes" if result.get("git_dirty") else "")
                    for results in runs for result in results]
            print(f"  {setup}: " + " AND ".join(dict.fromkeys(used)))
        print("\nlocal_options sent:")
        for setup, runs in setups.items():
            # The older files keep these options inside settings.
            sent = [result.get("local_options") or {name: result["settings"][name] for name in settings["local_options"] if name in result["settings"]}
                    for results in runs for result in results]
            print(f"  {setup}: " + " AND ".join(dict.fromkeys(json.dumps(options) if options else "none, not used by Claude" for options in sent)))


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    if sys.argv[1:] not in ([], ["--saved"]):
        sys.exit("Use: score.py  or  score.py --saved")
    try:
        current_settings = load_json("settings.json")
        if not sys.argv[1:]:
            # Stops before any model call if an answer is still blank.
            read_answer_key({path.name for path in FILES})
            run_round(current_settings)
        print_scorecard(current_settings)
    except AgentError as error:
        sys.exit(f"Stopped: {error}")
