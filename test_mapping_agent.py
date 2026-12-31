"""Self-check without calling any model.  Run: .venv\\Scripts\\python.exe test_mapping_agent.py"""
import contextlib
import io
import json

import make_report
import mapping_agent as agent
import score

SETTINGS = {**agent.load_json("settings.json"), "model": "local", "mode": "headers_only", "max_retries": 2, "instructions_version": 1}
SAMPLES = agent.FOLDER / "samples"
TARGETS = agent.get_targets(agent.load_json("schema.json"))


def good_item(number, **changes):
    return {"id": number, "bucket": "match", "target_field": "notes", "confidence": 0.95,
            "reason": "Test.", "needs_human": False, "question": None, **changes}


def problems_for(*items, count=1):
    columns = [{"id": number + 1} for number in range(count)]
    return agent.check_answer(json.dumps({"columns": items}), columns, TARGETS, 0.7)[1]


def test_header_rows():
    first_names = {"client_a_maple_demo": ("File No.", 17), "client_b_rio_demo": ("Nombre del Proyecto", 18),
                   "client_c_norte_demo": ("Ref #", 16)}
    for name, (first, count) in first_names.items():
        columns = agent.read_columns(SAMPLES / f"{name}.xlsx")
        assert (columns[0]["column_name"], len(columns)) == (first, count)
        assert all(len(column["samples"]) <= 5 for column in columns)


def test_values_are_sent_only_in_the_second_mode():
    columns = agent.read_columns(SAMPLES / "client_a_maple_demo.xlsx")
    assert "Maple Testerson" not in agent.build_request(columns, "headers_only")
    assert "Maple Testerson" in agent.build_request(columns, "headers_plus_values")


def test_checks():
    assert problems_for(good_item(1)) == []
    assert "record_id" not in TARGETS and len(TARGETS) == 14
    bad_items = [
        good_item(1, target_field="record_id"), good_item(1, target_field="invented"),
        good_item(1, target_field=None), good_item(1, bucket="custom_field"), good_item(1, bucket="other"),
        good_item(1, confidence=1.2), good_item(1, confidence=True), good_item(1, confidence="high"),
        good_item(1, confidence=0.5), good_item(1, needs_human=True), good_item(1, needs_human="no"),
        good_item(1, reason=""), good_item(1, reason="two\nlines"),
    ]
    for item in bad_items:
        assert problems_for(item), item
    assert problems_for(good_item(1), count=2)
    assert problems_for(good_item(1), good_item(1))
    assert problems_for(good_item(1), good_item(9))
    for text in ["", "sorry", "{}", '{"columns": [1]}', '{"columns": null}']:
        assert agent.check_answer(text, [{"id": 1}], TARGETS, 0.7)[1]


def test_retry_and_failure():
    requests = []

    def bad_then_good(instructions, request, answer_format, settings):
        requests.append(request)
        if len(requests) == 1:
            return "not json"
        return json.dumps({"columns": [good_item(n, confidence=0.6, question="Is it?") for n in range(1, 18)]})

    result = agent.map_file(SAMPLES / "client_a_maple_demo.xlsx", SETTINGS, bad_then_good)
    assert len(result["calls"]) == 2 and result["error"] is None and "not json" in requests[1]
    assert all(column["needs_human"] for column in result["columns"])  # low confidence always raises the flag
    assert result["settings"]["confidence_limit"] == 0.7 and result["engine"] == SETTINGS["local_engine"]
    assert all(call["seconds"] >= 0 for call in result["calls"])

    failed = agent.map_file(SAMPLES / "client_a_maple_demo.xlsx", SETTINGS, lambda *_: "never json")
    assert failed["error"] and len(failed["calls"]) == 3 and failed["columns"] == []


def test_agent_never_mentions_the_answer_key():
    assert "answer_key" not in (agent.FOLDER / "mapping_agent.py").read_text(encoding="utf-8").lower()


def test_unsloth_key_is_never_shown():
    fake_key = "sk-unsloth-FAKE123"
    real_read, real_open = agent.read_unsloth_key, agent.urllib.request.urlopen
    seen = []

    def refuse(request, timeout):
        seen.append(request.get_header("Authorization"))
        body = agent.tempfile.SpooledTemporaryFile()
        body.write(f"bad key {fake_key}".encode())
        body.seek(0)
        raise agent.urllib.error.HTTPError(request.full_url, 401, "no", {}, body)

    agent.read_unsloth_key, agent.urllib.request.urlopen = lambda: fake_key, refuse
    try:
        for name in ["unsloth", "strata"]:
            try:
                agent.ask_local("", "", {}, {**SETTINGS, "local_engine": name})
            except agent.AgentError as error:
                assert name == "strata" or fake_key not in str(error)
    finally:
        agent.read_unsloth_key, agent.urllib.request.urlopen = real_read, real_open
    assert seen == [f"Bearer {fake_key}", None]  # only Unsloth receives the key
    assert fake_key not in json.dumps(agent.describe_run({**SETTINGS, "local_engine": "unsloth"}))


def test_score():
    def key(name, bucket, target="", unsure=""):
        return {"source_file": "f", "column_name": name, "bucket": bucket, "target_field": target, "unsure": unsure}

    def answer(name, bucket, target, confidence, flag):
        return {"column_name": name, "bucket": bucket, "target_field": target, "confidence": confidence, "needs_human": flag}

    rows = [key("a", "match", "notes"), key("b", "match", "land_area"), key("c", "custom_field", "suggested_name", "Y"), key("d", "new_field")]
    results = [{"source_file": "f", "error": None, "columns": [
        answer("a", "match", "notes", 1.0, False), answer("b", "match", "notes", 0.9, False),
        answer("c", "custom_field", None, 0.5, True), answer("d", "custom_field", None, 0.7, False)]}]
    assert score.score(rows, results) == {
        "Right bucket": (3, 4), "Right field": (1, 2), "Mistakes not flagged": (2, 2),
        "Unsure flagged": (1, 1), "All flagged": (1, 4),
        "Right at 0.9 and up": (1, 2), "Right at 0.7 to 0.9": (0, 1), "Right at below 0.7": (1, 1),
    }


# The made-up runs below cover files A to C only, whatever else is in the samples folder.
THREE_FILES = [path for path in score.FILES if path.name in score.FILE_SETS["FILES A TO C"]]
KEY_ROWS = [{"source_file": path.name, "column_name": "a", "bucket": "match", "target_field": "notes", "unsure": ""}
            for path in THREE_FILES]


def fake_run(**changes):
    """One finished run in which every answer is right."""
    return [{
        "source_file": path.name, "date": "2026-01-01", "error": None, "calls": [{"seconds": 1.0}],
        "engine_version": "1", "model_name": "m", "context_size": 65536, "local_options": {}, "settings": {},
        "instructions_sha256": "same", "file_sha256": f"file {path.name}", "request_sha256": f"request {path.name}",
        "columns": [{"column_name": "a", "bucket": "match", "target_field": "notes", "confidence": 1.0, "needs_human": False}],
        **changes,
    } for path in THREE_FILES]


def test_failed_file_counts_as_wrong():
    run = fake_run()
    run[0].update(error="The model gave 3 bad answers.", columns=[])
    scores = score.score(KEY_ROWS, run)
    assert scores["Right bucket"] == scores["Right field"] == (2, 3)
    assert scores["Mistakes not flagged"] == (0, 1)
    row = score.summarise(KEY_ROWS, [fake_run(), run])
    assert row["Right bucket"] == "2 / 3 / 2.5" and row["Failed files"] == "1 of 6"


def test_different_runs_are_not_averaged():
    assert score.summarise(KEY_ROWS, [fake_run(), fake_run()])["Right bucket"] == "3 / 3 / 3.0"
    for name in ["engine_version", "model_name", "context_size", "local_options", "settings",
                 "instructions_sha256", "file_sha256", "request_sha256"]:
        row = score.summarise(KEY_ROWS, [fake_run(), fake_run(**{name: "changed"})])
        assert row["Right bucket"] == "NOT AVERAGED" and name in row["Reason"], name

    one_file_changed = fake_run()
    one_file_changed[1]["file_sha256"] = "changed"
    row = score.summarise(KEY_ROWS, [fake_run(), one_file_changed])
    assert row["Reason"] == f"file_sha256 of {score.FILES[1].name}"

    without_fingerprints = [fake_run(), fake_run()]
    for result in without_fingerprints[0] + without_fingerprints[1]:
        del result["request_sha256"]
    assert score.summarise(KEY_ROWS, without_fingerprints)["Right bucket"] == "NOT AVERAGED"

    # The commit is only a note, so it does not block the average.
    row = score.summarise(KEY_ROWS, [fake_run(git_commit="a", git_dirty=False), fake_run(git_commit="b", git_dirty=True)])
    assert row["Right bucket"] == "3 / 3 / 3.0"


def test_fingerprints():
    def result_for(mode, name="client_a_maple_demo"):
        return agent.map_file(SAMPLES / f"{name}.xlsx", {**SETTINGS, "mode": mode, "max_retries": 0}, lambda *_: "no answer")

    first, again = result_for("headers_only"), result_for("headers_only")
    with_values, other_file = result_for("headers_plus_values"), result_for("headers_only", "client_b_rio_demo")
    names = ["instructions_sha256", "file_sha256", "request_sha256"]
    assert all(len(first[name]) == 64 and first[name] == again[name] for name in names)
    assert [first[name] == with_values[name] for name in names] == [True, True, False]
    assert [first[name] == other_file[name] for name in names] == [True, False, False]
    assert "git_commit" in first and "git_dirty" in first


def test_saved_run_is_never_overwritten():
    settings = {**SETTINGS, "local_engine": "basalt"}
    saved = agent.result_path("basalt", settings["context_size"], "headers_only", 0, "client_a_maple_demo.xlsx")
    before = saved.read_bytes()

    def no_contact(*_, **__):
        raise AssertionError("The agent tried to contact an engine.")

    real_open, agent.urllib.request.urlopen = agent.urllib.request.urlopen, no_contact
    try:
        agent.map_file(SAMPLES / "client_a_maple_demo.xlsx", settings, run_number=0)
        stopped = False
    except agent.AgentError as error:
        stopped = "never overwritten" in str(error)
    finally:
        agent.urllib.request.urlopen = real_open
    assert stopped and saved.read_bytes() == before


def test_context_check():
    def reply_with(engine_name, size):
        """A fake engine reply. Size "missing" leaves the number out."""
        place = {"basalt": "max_context"}.get(engine_name, "context_length")
        reply = {"status": "loaded", **({} if size == "missing" else {place: size})}
        if engine_name == "strata":
            reply = {"data": [{"id": agent.get_engine({**SETTINGS, "local_engine": "strata"})["model"], **reply}]}
        return lambda request, timeout: io.BytesIO(json.dumps(reply).encode())

    real_read, real_open = agent.read_unsloth_key, agent.urllib.request.urlopen
    agent.read_unsloth_key = lambda: "fake"
    try:
        for engine_name in ["strata", "basalt", "unsloth"]:
            for size, should_stop in [(SETTINGS["context_size"], False), (32768, True), (None, True), ("missing", True)]:
                agent.urllib.request.urlopen = reply_with(engine_name, size)
                try:
                    agent.check_context_size({**SETTINGS, "local_engine": engine_name})
                    stopped = False
                except agent.AgentError:
                    stopped = True
                assert stopped == should_stop, (engine_name, size)
    finally:
        agent.read_unsloth_key, agent.urllib.request.urlopen = real_read, real_open


def instructions_for(version):
    reportable = agent.load_json("exposed_fields.json")["reportable"]
    return agent.build_instructions(agent.load_json("schema.json"), reportable, SETTINGS["confidence_limit"], version)


def test_version_1_requests_are_unchanged():
    """The saved version 1 results were made with exactly what version 1 sends today."""
    checked = 0
    for path in (agent.FOLDER / "results").glob("*_ctx*/run_*/*.json"):
        saved = json.loads(path.read_text(encoding="utf-8"))
        if "request_sha256" not in saved or saved.get("instructions_version", 1) != 1:
            continue
        columns = agent.read_columns(SAMPLES / saved["source_file"])
        sent = [instructions_for(1), agent.build_request(columns, saved["mode"]), agent.build_answer_format(TARGETS)]
        assert agent.sha256(json.dumps(sent)) == saved["request_sha256"], path
        checked += 1
    assert checked >= 72, checked


def test_version_2_adds_only_the_rule():
    assert instructions_for(2).replace(agent.ID_RULE, "") == instructions_for(1) != instructions_for(2)
    for path in score.FILES:
        for column in agent.read_columns(path):
            assert column["column_name"] not in agent.ID_RULE, column["column_name"]
    arguments = ("basalt", 65536, "headers_only", 1, "x.xlsx")
    assert agent.result_path(*arguments).parts[-3] == "basalt_ctx65536_headers_only"
    assert agent.result_path(*arguments, 2).parts[-3] == "basalt_ctx65536_headers_only_v2"


def test_file_sets_and_version_check():
    one_file = score.summarise(KEY_ROWS[:1], [fake_run(), fake_run()])
    assert one_file["Right bucket"] == "1 / 1 / 1.0" and one_file["Failed files"] == "0 of 2"
    both = fake_run() + fake_run(instructions_sha256="new", request_sha256="new")
    assert score.find_differences(both, ignore=("instructions_sha256", "request_sha256")) == []
    both = fake_run() + fake_run(engine_version="2")
    assert score.find_differences(both, ignore=("instructions_sha256", "request_sha256")) == ["engine_version"]


def test_progress_lines_only_when_asked():
    def good(instructions, request, answer_format, settings):
        return json.dumps({"columns": [good_item(n) for n in range(1, 18)]})

    quiet, shown = io.StringIO(), io.StringIO()
    with contextlib.redirect_stderr(quiet):
        quiet_result = agent.map_file(SAMPLES / "client_a_maple_demo.xlsx", SETTINGS, good)
    with contextlib.redirect_stderr(shown):
        result = agent.map_file(SAMPLES / "client_a_maple_demo.xlsx", SETTINGS, good, show_progress=True)
    assert quiet.getvalue() == ""
    for line in ["[1/4] Read 17 columns", "[2/4] Asking", "attempt 1 of 3", "[3/4] Checking the answer: ok"]:
        assert line in shown.getvalue()
    assert quiet_result["columns"] == result["columns"]  # progress changes nothing in the result


def test_report():
    def unsure(instructions, request, answer_format, settings):
        return json.dumps({"columns": [good_item(n, confidence=0.6, question="Is it <b>yours</b>?") for n in range(1, 18)]})

    result = agent.map_file(SAMPLES / "client_a_maple_demo.xlsx", SETTINGS, unsure)
    page = make_report.build_html(result)
    assert page.count("</script>") == 1 and "<b>yours</b>" not in page.replace("<\\/", "")  # data cannot break the page
    for column in result["columns"]:
        assert json.dumps(column["column_name"], ensure_ascii=False)[1:-1] in page
    assert page.count("Is it <b>yours<\\/b>?") == 17 and '"fields": ["project_name"' in page  # record_id is never offered
    for broken in [{"error": "failed", "columns": []}, {"error": None, "columns": []}]:
        try:
            make_report.build_html(broken)
            assert False, "a failed result must not make a report"
        except ValueError:
            pass
    for needed in ["Needs attention", "Matched", "proposed_name", "function picker", "New field: type a name"]:
        assert needed in page  # two tabs, and a real select with the schema fields plus a "new field" option
    assert "toFixed(2)" not in page and "conf-pct" in page and "Confidence is how sure the model says it is" in page  # confidence shown as a labeled percent, with an explanation
    assert "background:#f28c38" in page and ".bar > div.full" in page  # orange progress bar, green when everything is reviewed
    for needed in ["function stateIcon", "@keyframes drawcheck", "@keyframes ring", "ring 1.2s ease-out 2;"]:
        assert needed in page  # warning icon with a short two-pulse ring, and an animated check on approve
    assert page.count("prefers-reduced-motion") >= 2 and "ease-out infinite" not in page  # calm: no endless loop
    assert "<datalist" not in page  # a datalist hides its list once the box is filled, so we use a select
    assert 'needsAttention(i) ? "pending" : "approved"' in page  # confident matches start approved
    saved = json.loads((agent.FOLDER / "results" / "claude_ctx_default_headers_only_v2" / "run_1" / "client_d_tower_demo.json").read_text(encoding="utf-8"))
    demo = make_report.build_html(saved)
    assert demo.count('"column_name"') == len(saved["columns"]) == 18
    assert "answer_key" not in (agent.FOLDER / "make_report.py").read_text(encoding="utf-8").lower()


def test_start_page():
    import tempfile
    from pathlib import Path

    saved = agent.FOLDER / "results" / "claude_ctx_default_headers_only_v2" / "run_1"
    with tempfile.TemporaryDirectory() as folder:
        index = make_report.write_site(saved, folder).read_text(encoding="utf-8")
        files = sorted(p.name for p in saved.glob("*.json"))
        assert len(files) == 4
        for name in files:
            source = Path(name).stem + ".xlsx"
            link = f'href="report_{Path(name).stem}.html"'
            assert source in index and link in index  # one card per client file, linked to its report
            report = (Path(folder) / f"report_{Path(name).stem}.html").read_text(encoding="utf-8")
            assert 'href="index.html">\u2190 Back to files' in report and f'"source_file": "{source}"' in report
            label = {"client_a_maple_demo": "Option A - Maple", "client_b_rio_demo": "Option B - Rio", "client_c_norte_demo": "Option C - Norte", "client_d_tower_demo": "Option D - Tower"}[Path(name).stem]
            assert f"<h3>{label}</h3>" in index and f'"display_name": "{label}"' in report  # friendly names on the card and the report
            assert f'<div class="file">{source}</div>' in index  # the real file name stays, as small text
            assert "saved result from" in report and "<h1" in report  # the report says which file and which saved run
            assert 'href="fields.html">Our fields' in report and "resolveField" in report and "Field removed" in report  # reports use the editable field list
            assert '["all", "All"' in report and 'tab === "all"' in report and "aria-pressed" in report  # a third tab with every column
        assert "need a person" not in index and "need attention" not in index.lower()  # the visitor discovers that inside the report
        assert 'href="fields.html"' in index  # the start page links to the field list
        assert "prefers-reduced-motion" in index and "b-match" in index  # animated example, calm for people who turn motion off
        assert 'id="replay"' not in index and "3600 + 7000" in index and "if (!calm) loop();" in index  # loops with a pause, not with reduced motion
        assert 'id="files" class="closed"' in index and 'e.preventDefault(); openFiles(true)' in index  # "Try it" opens the options
        assert "__ROWS__" not in index and "__CARDS__" not in index and "__FROM__" not in index
    for empty in [Path(tempfile.gettempdir()) / "no_such_results_folder"]:
        try:
            make_report.write_site(empty, Path(tempfile.gettempdir()) / "unused_site")
            assert False, "no saved results must not make a start page"
        except ValueError:
            pass


def test_fields_page():
    import hashlib
    import tempfile
    from pathlib import Path

    schema_file, exposed_file = agent.FOLDER / "schema.json", agent.FOLDER / "exposed_fields.json"
    sha = lambda p: hashlib.sha256(p.read_bytes()).hexdigest()
    before = (sha(schema_file), sha(exposed_file))
    with tempfile.TemporaryDirectory() as folder:
        make_report.write_site(agent.FOLDER / "results" / "claude_ctx_default_headers_only_v2" / "run_1", folder)
        page = (Path(folder) / "fields.html").read_text(encoding="utf-8")
    assert before == (sha(schema_file), sha(exposed_file))  # the page never changes the test files
    schema = json.loads(schema_file.read_text(encoding="utf-8"))
    reportable = json.loads(exposed_file.read_text(encoding="utf-8"))["reportable"]
    start = page.index('{"fields": ['); end = page.index("}.fields.map") + 1
    shown = json.loads(page[start:end].replace("<\\/", "</"))["fields"]
    assert [f["name"] for f in shown] == [f["name"] for f in schema["fields"]] and shown[0]["name"] == "record_id"
    assert all(f["reportable"] == reportable[f["name"]] for f in shown) and any(not f["reportable"] for f in shown) and any(f["reportable"] for f in shown)
    for needed in ["Edits do not re-run the agent", "Add a field", "Export the list (CSV)", "Reset to original", 'const KEY = "mapping-fields:v1"', "Created by the system", "Remove"]:
        assert needed in page
    report = make_report.build_html(json.loads((agent.FOLDER / "results" / "claude_ctx_default_headers_only_v2" / "run_1" / "client_d_tower_demo.json").read_text(encoding="utf-8")))
    assert 'const FIELD_KEY = "mapping-fields:v1"' in report  # the report reads the same saved list as the fields page
    assert "record_id" not in report.split('"fields": [')[1].split("]")[0]  # the system field is never offered as a choice


if __name__ == "__main__":
    for name, test in list(globals().items()):
        if name.startswith("test_"):
            test()
            print(f"passed: {name}")
