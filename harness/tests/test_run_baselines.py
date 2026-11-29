"""Tests for the script baseline runner. No network, Node or Go needed."""

import csv
import os
import sys

import pytest

from harness.baselines import run_baselines as rb

ALLOWED = set(rb.DEFAULT_ALLOWED_HOSTS)


def test_next_run_number_skips_other_ids_and_continues_after_the_highest(tmp_path):
    manifest = tmp_path / "b.csv"
    assert rb.next_run_number(manifest) == 1
    manifest.write_text(
        ",".join(rb.MANIFEST_COLUMNS) + "\n"
        "b-0003,script_got,,baseline,b-windows,local,\n"
        "dev-b-abc123,script_got,,baseline,b-windows,local,\n"
        "b-0010,script_curl,,baseline,b-windows,local,\n"
        "a-0099,codex,,persona,a-mac,home,\n"
    )
    assert rb.next_run_number(manifest) == 11
    assert rb.format_run_id(11) == "b-0011"


def test_dev_ids_are_dropped_by_the_loader_prefix():
    assert rb.dev_run_id().startswith("dev-")


def test_manifest_rows_append_after_existing_header_and_missing_newline(tmp_path):
    manifest = tmp_path / "b.csv"
    manifest.write_text(",".join(rb.MANIFEST_COLUMNS))  # header only, no trailing newline
    row = {
        "run_id": "b-0001",
        "label_agent": "script_axios-1.8.4",
        "label_model": "",
        "label_user": "baseline",
        "machine": "b-windows",
        "network": "local",
        "notes": "axios 1.8.4; node 22.23.2; site site1",
    }
    rb.append_manifest_row(manifest, row)
    rb.append_manifest_row(manifest, {**row, "run_id": "b-0002"})
    with manifest.open(newline="") as stream:
        rows = list(csv.DictReader(stream))
    assert [r["run_id"] for r in rows] == ["b-0001", "b-0002"]
    assert rows[0]["notes"] == row["notes"]


def test_manifest_header_is_written_for_a_new_file(tmp_path):
    manifest = tmp_path / "runs" / "b.csv"
    rb.append_manifest_row(manifest, dict.fromkeys(rb.MANIFEST_COLUMNS, "x"))
    assert manifest.read_text().splitlines()[0] == ",".join(rb.MANIFEST_COLUMNS)


def test_manifest_row_must_have_every_column(tmp_path):
    with pytest.raises(ValueError, match="missing"):
        rb.append_manifest_row(tmp_path / "b.csv", {"run_id": "b-0001"})


def test_four_part_versions_are_cut_for_the_private_data_guard():
    assert (
        rb.safe_version("Windows 10 (10.0.26200.1234); curl 8.21.0") == "Windows 10 (10.0.26200); curl 8.21.0"
    )
    assert rb.safe_version("python 3.12.9") == "python 3.12.9"


def test_base_url_refuses_hosts_outside_the_allowlist():
    url = rb.base_url(rb.DEFAULT_URL_TEMPLATE, "site1", "b-0001", ALLOWED)
    assert url == "https://site1.test:8443/r/b-0001/"
    with pytest.raises(ValueError, match="refusing"):
        rb.base_url("https://example.org/r/{run_id}/", "site1", "b-0001", ALLOWED)
    with pytest.raises(ValueError, match="scheme"):
        rb.base_url("ftp://site1.test/r/{run_id}/", "site1", "b-0001", ALLOWED)


def test_allowlist_can_be_extended_from_the_environment():
    hosts = rb.allowed_hosts({"WH_ALLOWED_HOSTS": "Site1.Example.org, other.example.org"})
    assert {"site1.example.org", "other.example.org", "site1.test"} <= hosts


@pytest.mark.parametrize("name", list(rb.STACKS))
def test_every_stack_builds_a_command_ending_in_the_run_url(name):
    url = "https://site1.test:8443/r/b-0001/"
    built = rb.commands(rb.STACKS[name], url)
    assert built
    for argv, cwd in built:
        assert any(url in part for part in argv)
        assert cwd.is_dir()


def test_curl_runs_its_shell_script_with_bash():
    [(argv, cwd)] = rb.commands(rb.STACKS["curl"], "https://site1.test:8443/r/b-0001/")
    assert argv[:2] == [rb.bash_binary(), "fetch_curl.sh"]
    assert cwd == rb.HERE / "curl"


def test_curl_script_makes_the_same_four_requests_as_the_other_stacks():
    script = (rb.HERE / "curl" / "fetch_curl.sh").read_text()
    steps = [line for line in script.splitlines() if line.startswith("step ")]
    assert [line.split('"')[1] for line in steps] == [
        "GET index.html",
        "GET input.html",
        "GET submit",
        "POST submit",
    ]
    assert "-G" in steps[2] and "-G" not in steps[3]


def test_schannel_curl_is_skipped_by_default_but_other_curls_are_not():
    curl = rb.STACKS["curl"]
    assert rb.skipped_by_default(curl, "curl 8.21.0; tls Schannel")
    assert rb.skipped_by_default(curl, "curl 8.5.0; tls OpenSSL/3.0.13") is None
    assert rb.skipped_by_default(rb.STACKS["got"], "got 16.2.0; node 22.23.2") is None


def test_curl_norevoke_runs_only_for_schannel_and_passes_its_flag():
    norevoke = rb.STACKS["curl-norevoke"]
    assert rb.skipped_by_default(norevoke, "curl 8.21.0; tls Schannel") is None
    assert rb.skipped_by_default(norevoke, "curl 8.5.0; tls OpenSSL/3.0.13")
    assert rb.skipped_by_default(norevoke, None)
    assert norevoke.label == "script_curl-norevoke"
    [(argv, _)] = rb.commands(norevoke, "https://site1.test:8443/r/b-0001/", "hi")
    assert argv[-1] == "--ssl-no-revoke" and argv[:2] == [rb.bash_binary(), "fetch_curl.sh"]
    [(argv, _)] = rb.commands(rb.STACKS["curl"], "https://site1.test:8443/r/b-0001/", "hi")
    assert argv[-1] == "hi"  # plain curl gets no extra flag


def test_script_files_exist_for_every_stack():
    for stack in rb.STACKS.values():
        if stack.kind in ("node", "python", "curl"):
            assert (rb.HERE / stack.kind / stack.target).is_file(), stack.name
        if stack.kind == "go":
            assert (rb.HERE / "go" / stack.target / "main.go").is_file(), stack.name


def test_python_stacks_use_the_current_interpreter():
    argv, _ = rb.commands(rb.STACKS["requests"], "https://site1.test:8443/r/b-0001/")[0]
    assert argv[0] == sys.executable


def test_child_environment_points_every_stack_at_the_ca(tmp_path):
    ca = tmp_path / "ca.pem"
    env = rb.child_environment(ca, {"PATH": "x"})
    for variable in ("NODE_EXTRA_CA_CERTS", "REQUESTS_CA_BUNDLE", "SSL_CERT_FILE", "CURL_CA_BUNDLE"):
        assert env[variable] == str(ca)
    assert env["PATH"] == "x"
    assert "SSL_CERT_FILE" not in rb.child_environment(None, {})


def test_plan_covers_every_combination_once_in_a_reproducible_order():
    stacks = [rb.STACKS["got"], rb.STACKS["curl"]]
    first = rb.plan(stacks, ["site1", "site2"], 3, seed=7)
    again = rb.plan(stacks, ["site1", "site2"], 3, seed=7)
    assert [(j.stack.name, j.site, j.trial) for j in first] == [
        (j.stack.name, j.site, j.trial) for j in again
    ]
    assert len({(j.stack.name, j.site, j.trial) for j in first}) == 12


def test_dry_run_writes_no_manifest_row(tmp_path, capsys):
    manifest = tmp_path / "b.csv"
    code = rb.main(
        ["--stacks", "urllib", "--trials", "2", "--sites", "site1", "--dry-run", "--manifest", str(manifest)]
    )
    assert code == 0
    assert not manifest.exists()
    out = capsys.readouterr().out
    assert "b-0001" in out and "b-0002" in out and os.path.basename(sys.executable) in out


def test_unknown_stack_is_rejected():
    with pytest.raises(SystemExit):
        rb.parse_args(["--stacks", "wget"])


def test_member_sets_run_id_prefix_manifest_and_machine(tmp_path):
    manifest = tmp_path / "c.csv"
    manifest.write_text("run_id,label_agent\nc-0004,x\nb-0009,y\n", encoding="utf-8")
    assert rb.next_run_number(manifest, "c") == 5
    assert rb.format_run_id(5, "c") == "c-0005"
    assert rb.dev_run_id("c").startswith("dev-c-")
    args = rb.parse_args(["--member", "c"])
    assert args.manifest == rb.ROOT / "runs" / "c.csv"
    assert args.machine.startswith("c-")
    default = rb.parse_args([])
    assert default.manifest == rb.ROOT / "runs" / "b.csv" and default.machine.startswith("b-")


def test_think_time_is_validated_and_normalized():
    assert rb.parse_think_time(None) == ""
    assert rb.parse_think_time("") == ""
    assert rb.parse_think_time("0") == ""
    assert rb.parse_think_time("3") == "3"
    assert rb.parse_think_time(" 2.5-6.0 ") == "2.5-6"
    assert rb.parse_think_time("4-4") == "4"
    for bad in ("x", "6-2", "-1", "1-", f"1-{rb.MAX_THINK_SECONDS + 1}"):
        with pytest.raises(ValueError):
            rb.parse_think_time(bad)
    with pytest.raises(SystemExit):
        rb.parse_args(["--think-time", "6-2"])
    assert rb.parse_args(["--think-time", "2-6"]).think_time == "2-6"
    assert rb.parse_args([]).think_time == ""


def test_think_time_reaches_the_stacks_and_stray_values_are_removed(tmp_path):
    env = rb.child_environment(None, {"PATH": "x", "WH_THINK_TIME": "9"})
    assert "WH_THINK_TIME" not in env  # not asked for, so not passed on
    env = rb.child_environment(None, {"PATH": "x"}, think_time="2-6")
    assert env["WH_THINK_TIME"] == "2-6" and env["PATH"] == "x"


def test_python_stacks_read_the_same_think_time_format():
    import importlib.util

    spec = importlib.util.spec_from_file_location("baseline_common", rb.HERE / "python" / "common.py")
    common = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(common)
    assert common.think_range(None) == (0.0, 0.0)
    assert common.think_range("3") == (3.0, 3.0)
    assert common.think_range("2-6") == (2.0, 6.0)
    with pytest.raises(SystemExit):
        common.think_range("6-2")


def test_curl_binary_reaches_the_script_and_stray_values_are_removed(monkeypatch):
    found = os.path.join("Program Files", "Git", "mingw64", "bin", "curl.EXE")  # this OS's separators
    monkeypatch.setattr(rb.shutil, "which", lambda name: found)
    env = rb.child_environment(None, {"PATH": "x", "WH_CURL": "/stray/curl"})
    assert env["WH_CURL"] == "Program Files/Git/mingw64/bin/curl.EXE"  # forward slashes, for bash
    monkeypatch.setattr(rb.shutil, "which", lambda name: None)
    assert "WH_CURL" not in rb.child_environment(None, {"PATH": "x", "WH_CURL": "/stray/curl"})


@pytest.mark.parametrize(
    "path",
    [
        r"C:\Windows\System32\bash.exe",
        r"c:\windows\system32\BASH.EXE",
        "C:/Windows/System32/bash.exe",
        r"C:\Users\someone\AppData\Local\Microsoft\WindowsApps\bash.exe",
    ],
)
def test_wsl_and_windowsapps_bash_are_refused_on_windows(monkeypatch, path):
    monkeypatch.setattr(rb, "on_windows", lambda: True)
    message = rb.check_bash(path)
    assert message is not None and path in message
    assert "usr\\bin" in message and "System32" in message


@pytest.mark.parametrize(
    "path", [r"C:\Program Files\Git\usr\bin\bash.exe", r"C:\Program Files\Git\bin\bash.exe"]
)
def test_git_bash_is_accepted_on_windows(monkeypatch, path):
    monkeypatch.setattr(rb, "on_windows", lambda: True)
    assert rb.check_bash(path) is None


def test_no_bash_is_refused_off_windows(monkeypatch):
    monkeypatch.setattr(rb, "on_windows", lambda: False)
    for path in ("/usr/bin/bash", "/bin/bash", r"C:\Windows\System32\bash.exe"):
        assert rb.check_bash(path) is None


def test_runner_stops_before_curl_stacks_with_wsl_bash(tmp_path, monkeypatch, capsys):
    monkeypatch.setattr(rb, "on_windows", lambda: True)
    monkeypatch.setattr(rb, "bash_binary", lambda: r"C:\Windows\System32\bash.exe")
    monkeypatch.setattr(rb, "probe", lambda stack: "curl 8.0.0; tls OpenSSL/3.0.0")
    manifest = tmp_path / "b.csv"
    rest = ["--trials", "1", "--sites", "site1", "--dry-run", "--manifest", str(manifest)]
    assert rb.main(["--stacks", "curl", *rest]) == 1
    captured = capsys.readouterr()
    assert "WSL" in captured.err and "trial" not in captured.out
    assert rb.main(["--stacks", "urllib", *rest]) == 0  # stacks that don't use bash still run
