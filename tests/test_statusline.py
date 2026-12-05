from __future__ import annotations

import io
import json
import os
import subprocess
import sys
from pathlib import Path
from typing import NoReturn

import pytest

import statusline as sl
from statusline import (
    BRANCH,
    CALENDAR,
    CHIP,
    CLOCK,
    CPU,
    DIFF,
    DIM,
    HOST,
    HOURGLASS,
    MEMORY,
    PR,
    ROBOT,
    TIMER,
    TREE,
    bar,
    cache_seg,
    context_seg,
    duration,
    human,
    load_settings,
    pretty_model,
    render_main,
    render_subagents,
    setup_entries,
    write_json,
)

F, H, E = sl.CIRCLES["circles"]  # expectations assume the default circles bar


def strip(s: str) -> str:
    return sl.ANSI.sub("", s)


@pytest.mark.parametrize(
    ("n", "want"),
    [(54677, "55k"), (1_000_000, "1M"), (1500, "1.5k"), (999, "999"), (999_499, "999k"), (999_500, "1M")],
)
def test_human(n: int, want: str) -> None:
    assert human(n) == want


@pytest.mark.parametrize(
    ("pct", "style", "want"),
    [
        (0, None, E * 5),
        (10, None, H + E * 4),
        (60, None, F * 3 + E * 2),
        (100, None, F * 5),
        (10, "circles-fa", "" + "" * 4),
    ],
)
def test_bar_circles(pct: float, style: str | None, want: str) -> None:
    assert bar(pct, style) == want


def test_bar_line() -> None:
    assert strip(bar(30, "line")) == "▬" * 10
    assert bar(30, "line").startswith("▬▬▬" + DIM)


@pytest.mark.parametrize(("seconds", "want"), [(2 * 3600 + 14 * 60, "2h14m"), (3 * 86400 + 4 * 3600, "3d4h")])
def test_duration(seconds: int, want: str) -> None:
    assert duration(seconds) == want


@pytest.mark.parametrize(
    ("model_id", "want"),
    [
        ("claude-haiku-5-5", "Haiku 5.5"),
        ("claude-opus-4-20250514", "Opus 4"),
        ("claude-sonnet-4-5-20250929", "Sonnet 4.5"),
        ("", ""),
    ],
)
def test_pretty_model(model_id: str, want: str) -> None:
    assert pretty_model(model_id) == want


@pytest.mark.parametrize(
    ("used", "window", "used_pct", "want"),
    [
        # auto-compact at 400k on a 1M model: % and bar count toward 400k
        (180_000, 1_000_000, 45, "180k/400k·1M (45%)"),
        # auto-compact window equals the full window: one number
        (180_000, 200_000, 90, "180k/200k (90%)"),
        # no used_percentage yet: % of the full window
        (180_000, 1_000_000, None, "180k/1M (18%)"),
        # integer % too coarse to derive the window: hide it, keep Claude Code's %
        (8_000, 1_000_000, 2, "8k/1M (2%)"),
    ],
)
def test_context_seg_auto_compact(used: int, window: int, used_pct: int | None, want: str) -> None:
    assert strip(context_seg(used, window, used_pct)).endswith(want)


def test_render_main_linked_worktree() -> None:
    data = {
        "model": {"id": "claude-opus-5-5", "display_name": "Opus 5.5"},
        "cost": {"total_lines_added": 12, "total_lines_removed": 3},
        "context_window": {
            "context_window_size": 1_000_000,
            "current_usage": {
                "input_tokens": 2,
                "cache_creation_input_tokens": 1252,
                "cache_read_input_tokens": 53423,
            },
        },
        "rate_limits": {
            "five_hour": {"used_percentage": 23, "resets_at": 1000 + 8040},
            "seven_day": {"used_percentage": 25, "resets_at": 1000 + 3 * 86400 + 4 * 3600},
        },
        "effort": {"level": "medium"},
        "prompt_cache": {"caching_observed": True, "warm": True, "expires_at": 1000 + 42 * 60},
    }
    linked = [
        {
            "branch": "feat-x",
            "worktree": {
                "path": "/r/repo.feat-x",
                "main": False,
                "current": True,
                "changes": {"staged": False, "modified": True, "diff": {"added": 1}},
            },
            "upstream": {"ahead": 2, "behind": 1},
            "marker": "🤖",
        },
        {"branch": "main", "marker": "💬", "worktree": {"path": "/r/repo", "main": True}},
        {"branch": "b", "marker": "🤖", "worktree": {"path": "/r/repo.b"}},
        {"branch": "c", "marker": "🤖", "worktree": {"path": "/r/repo.c"}},
    ]
    assert strip(render_main(data, now=1000, items=linked)).split("\n") == [
        f"{ROBOT} Opus 5.5 · medium │ {CHIP} {H}{E * 4} 55k/1M (5%) │ {DIFF} +12 -3 │ "
        f"{TREE} repo.feat-x ({BRANCH} feat-x) ● ⇡2 ⇣1 🤖 │ {TREE} 1💬 2🤖",
        f"{CLOCK} 5h {F}{E * 4} 23% ↻ 2h14m │ {CALENDAR} 7d {F}{H}{E * 3} 25% ↻ 3d4h │ {HOURGLASS} 42m",
    ]


def test_render_main_clean_main_branch() -> None:
    main = [
        {
            "branch": "main",
            "worktree": {"path": "/r/repo", "main": True, "current": True, "changes": {"modified": False}},
            "upstream": {"ahead": 0, "behind": 0},
        }
    ]
    assert strip(render_main({"model": {"display_name": "Opus"}}, items=main)) == f"{ROBOT} Opus │ {BRANCH} main"


def test_cache_seg_expired() -> None:
    pc = {"caching_observed": True, "warm": True, "expires_at": 900}
    assert strip(cache_seg(pc, 1000)) == f"{HOURGLASS} cold"


def test_render_subagents() -> None:
    task = {
        "id": "t1",
        "agentType": "explore",
        "model": "claude-haiku-5-5",
        "effort": "low",
        "tokenCount": 34000,
        "contextWindowSize": 200000,
    }
    row = json.loads(render_subagents({"tasks": [task]}))
    assert row["id"] == "t1"
    assert strip(row["content"]) == f"{ROBOT} explore │ Haiku 5.5 · low │ {CHIP} {F}{E * 4} 34k/200k (17%)"
    row = json.loads(render_subagents({"tasks": [{**task, "effort": 16000}]}))
    assert strip(row["content"]).startswith(f"{ROBOT} explore │ Haiku 5.5 · 16k │")


@pytest.mark.parametrize(
    ("pr", "want"),
    [
        ({"number": 42, "review_state": "approved"}, f"{PR} #42 ✓"),
        ({"number": 7, "review_state": "changes_requested"}, f"{PR} #7 ✗"),
        ({"number": 7}, f"{PR} #7"),
    ],
)
def test_render_main_pr(pr: dict, want: str) -> None:
    assert strip(render_main({"pr": pr}, items=[])) == want


def test_render_main_cost_and_duration_opt_in(monkeypatch: pytest.MonkeyPatch) -> None:
    data = {"cost": {"total_cost_usd": 1.234, "total_duration_ms": 3_720_000}}
    assert render_main(data, items=[]) == ""  # off by default
    monkeypatch.setattr(sl, "SHOW", {"cost", "duration"})
    assert strip(render_main(data, items=[])) == f"$1.23 │ {TIMER} 1h02m"
    assert strip(render_main({"cost": {"total_duration_ms": 59_000}}, items=[])) == ""  # under a minute


def test_render_subagents_status_label_description(monkeypatch: pytest.MonkeyPatch) -> None:
    task = {"id": "t1", "name": "rev", "status": "running", "description": "review auth", "label": "review auth"}
    content = lambda t: strip(json.loads(render_subagents({"tasks": [t]}))["content"])  # noqa: E731
    assert content(task) == f"\uf04b {ROBOT} rev"  # label equal to description is a copy, not progress
    assert content({**task, "status": "?", "label": "reading a-very-long-file-name.py"}) == (
        f"{ROBOT} rev · reading a-very-long-fil…"
    )
    monkeypatch.setattr(sl, "ICONS", "emoji")
    monkeypatch.setattr(sl, "SHOW", {"description"})
    assert content({**task, "status": "completed"}) == f"✅ {ROBOT} rev │ review auth"


def test_subagent_description_fits_columns(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(sl, "SHOW", {"description"})
    task = {
        "id": "t1",
        "name": "rev",
        "label": "checking auth.py",
        "description": "x" * 200,
        "model": "claude-haiku-5-5",
        "effort": "high",
        "tokenCount": 34000,
        "contextWindowSize": 200000,
    }
    row = lambda columns: json.loads(render_subagents({"columns": columns, "tasks": [task]}))["content"]  # noqa: E731
    assert sl.cells(row(120)) == 120
    assert "xxx" in row(120)
    assert "xxx" not in row(60)  # the other segments already take more than 60 cells


def test_trim_counts_wide_chars() -> None:
    assert sl.trim("ab", 2) == "ab"
    assert sl.trim("🤖🤖🤖🤖", 7) == "🤖🤖🤖…"  # each 🤖 is 2 cells: 3 + … fit in 7


def test_render_error_is_shown(monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]) -> None:
    monkeypatch.setattr(sys, "stdin", io.StringIO('{"model": {"display_name": 5}}'))

    def boom(_: object) -> NoReturn:
        raise ValueError("first\nsecond")

    monkeypatch.setattr(sl, "render_main", boom)
    assert run("render") == 0
    out = capsys.readouterr()
    assert strip(out.out) == "cc-statusline: ValueError: first\n"
    assert "Traceback" in out.err


def test_render_rejects_unknown_show() -> None:
    assert run("render", "--show", "cost,nope") == 2


def test_wt_items_cache(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("XDG_CACHE_HOME", str(tmp_path))
    monkeypatch.setattr(sl.shutil, "which", lambda _: "/bin/wt")
    calls: list[list[str]] = []

    def fake_run(cmd: list[str], **_: object) -> subprocess.CompletedProcess[str]:
        calls.append(cmd)
        return subprocess.CompletedProcess(cmd, 0, stdout='{"items": [{"branch": "main"}]}')

    monkeypatch.setattr(sl.subprocess, "run", fake_run)
    assert sl.wt_items("/r/repo") == [{"branch": "main"}]
    assert sl.wt_items("/r/repo") == [{"branch": "main"}]  # fresh cache: wt not run again
    assert len(calls) == 1
    (cache,) = (tmp_path / "cc-statusline").iterdir()
    os.utime(cache, (0, 0))  # expired
    assert sl.wt_items("/r/repo") == [{"branch": "main"}]
    assert len(calls) == 2
    cache.write_text("{broken")
    os.utime(cache, (0, 0))

    def hung(*_: object, **__: object) -> NoReturn:
        raise subprocess.TimeoutExpired("wt", 2)

    monkeypatch.setattr(sl.subprocess, "run", hung)
    assert sl.wt_items("/r/repo") == []  # broken cache and a hung wt: no git info, no crash


def test_render_subagent_flag(monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]) -> None:
    monkeypatch.setattr(sys, "stdin", io.StringIO('{"tasks": [{"id": "t1", "name": "rev"}]}'))
    assert run("render", "--subagent") == 0
    assert json.loads(capsys.readouterr().out)["id"] == "t1"


def test_version(capsys: pytest.CaptureFixture[str]) -> None:
    assert run("--version") == 0
    assert capsys.readouterr().out.startswith("cc-statusline ")


def run(*argv: str) -> int | str | None:
    try:
        return sl.main(list(argv))
    except SystemExit as e:
        return e.code


@pytest.fixture
def settings(tmp_path: Path) -> str:
    return str(tmp_path / "settings.json")


def setup(settings: str, *args: str) -> int | str | None:
    return run("setup", "--settings", settings, *args)


def test_setup_updates_own_old_entry(settings: str) -> None:
    old = {"type": "command", "command": 'python3 -X lazy_imports=all "/x/cc-statusline/statusline.py" render'}
    write_json(settings, {"model": "opus", "statusLine": old})
    assert setup(settings, "--dry-run") == 0
    assert load_settings(settings)["statusLine"] == old
    assert setup(settings) == 0
    assert load_settings(settings) == {"model": "opus", **setup_entries("circles", 60)}
    assert load_settings(settings + ".bak")["statusLine"] == old
    assert setup(settings) == 0  # noop
    assert not Path(settings + ".tmp").exists()


def test_setup_line_bar_without_refresh(settings: str) -> None:
    assert setup(settings, "--bar", "line", "--refresh-interval", "0") == 0
    s = load_settings(settings)
    assert "refreshInterval" not in s["statusLine"]
    assert "--bar line" in s["subagentStatusLine"]["command"]


def test_setup_writes_cc_statusline_commands(settings: str) -> None:
    assert setup(settings, "--bar", "line") == 0
    s = load_settings(settings)
    assert s["statusLine"]["command"] == "cc-statusline render --bar line"
    assert s["subagentStatusLine"]["command"] == "cc-statusline render --subagent --bar line"


def test_setup_writes_show_and_icons(settings: str) -> None:
    assert setup(settings, "--show", "duration,cost", "--show", "cost", "--icons", "emoji") == 0
    s = load_settings(settings)
    assert s["statusLine"]["command"] == "cc-statusline render --show cost,duration --icons emoji"
    assert s["subagentStatusLine"]["command"] == "cc-statusline render --subagent --show cost,duration --icons emoji"


def test_setup_refuses_foreign_entry_without_force(settings: str) -> None:
    foreign = {"type": "command", "command": "npx ccstatusline@latest"}
    write_json(settings, {"statusLine": foreign})
    assert setup(settings) == 1
    assert load_settings(settings) == {"statusLine": foreign}  # nothing written
    assert setup(settings, "-f") == 0
    assert load_settings(settings)["statusLine"] == setup_entries("circles", 60)["statusLine"]


def test_setup_writes_through_symlink(tmp_path: Path) -> None:
    real = tmp_path / "dotfiles" / "settings.json"
    write_json(str(real), {"model": "opus"})
    link = tmp_path / "settings.json"
    link.symlink_to(real)
    assert setup(str(link)) == 0
    assert link.is_symlink()
    assert load_settings(str(real))["statusLine"] == setup_entries("circles", 60)["statusLine"]


def test_setup_rejects_negative_refresh_interval(settings: str) -> None:
    assert setup(settings, "--refresh-interval", "-5") == 2
    assert not Path(settings).exists()


def test_setup_rejects_invalid_json(settings: str) -> None:
    Path(settings).write_text("{oops")
    assert setup(settings) == 2


def test_setup_creates_missing_file(tmp_path: Path) -> None:
    assert setup(str(tmp_path / "new" / "settings.json")) == 0


def test_setup_refuses_users_own_statusline_py(settings: str) -> None:
    own = {"type": "command", "command": "python3 ~/.claude/statusline.py"}
    write_json(settings, {"statusLine": own})
    assert setup(settings) == 1
    assert load_settings(settings) == {"statusLine": own}
    hooks = {"type": "command", "command": "python3 ~/.claude/hooks/statusline.py"}
    write_json(settings, {"statusLine": hooks})
    assert setup(settings) == 1


def test_setup_keeps_first_backup(settings: str) -> None:
    write_json(settings, {"model": "opus"})
    assert setup(settings) == 0
    assert setup(settings, "--bar", "line") == 0
    assert load_settings(settings + ".bak") == {"model": "opus"}  # the original, not run 1's output


def test_render_subagents_skips_task_without_id() -> None:
    rows = render_subagents({"tasks": [{"id": "t1", "name": "a"}, {"name": "b"}]}).split("\n")
    assert [json.loads(r)["id"] for r in rows] == ["t1"]


PMSET = """Now drawing from '{src}'
 -InternalBattery-0 (id=23658595)\t{body}\tpresent: true
"""


@pytest.mark.parametrize(
    ("src", "body", "want"),
    [
        ("Battery Power", "95%; discharging; 7:46 remaining", {"pct": 95, "charging": False, "left": 27960}),
        ("Battery Power", "40%; discharging; (no estimate)", {"pct": 40, "charging": False, "left": None}),
        ("AC Power", "60%; charging; 1:10 remaining", {"pct": 60, "charging": True, "left": None}),
        ("AC Power", "100%; charged; 0:00 remaining", {"pct": 100, "charging": True, "left": None}),
        ("AC Power", "80%; AC attached; not charging", {"pct": 80, "charging": True, "left": None}),
    ],
)
def test_parse_pmset(src: str, body: str, want: dict) -> None:
    assert sl.parse_pmset(PMSET.format(src=src, body=body)) == want


def test_parse_pmset_desktop() -> None:
    assert sl.parse_pmset("Now drawing from 'AC Power'\n") is None
    assert sl.parse_pmset("") is None


def test_sys_battery(tmp_path: Path) -> None:
    assert sl.sys_battery(str(tmp_path / "missing")) is None
    (tmp_path / "AC").mkdir()
    assert sl.sys_battery(str(tmp_path)) is None  # desktop: no BAT*
    bat = tmp_path / "BAT0"
    bat.mkdir()
    for name, value in {
        "capacity": "42",
        "status": "Discharging",
        "energy_now": "30000000",
        "power_now": "10000000",
    }.items():
        (bat / name).write_text(value + "\n")
    assert sl.sys_battery(str(tmp_path)) == {"pct": 42, "charging": False, "left": 3 * 3600}
    (bat / "power_now").write_text("0\n")  # no rate yet
    assert sl.sys_battery(str(tmp_path)) == {"pct": 42, "charging": False, "left": None}
    (bat / "status").write_text("Charging\n")
    assert sl.sys_battery(str(tmp_path)) == {"pct": 42, "charging": True, "left": None}


def test_parse_vm_stat() -> None:
    out = """Mach Virtual Memory Statistics: (page size of 16384 bytes)
Pages free:                                    18626.
Pages wired down:                             200000.
Pages purgeable:                               10000.
"Translation faults":                     6526192428.
Anonymous pages:                              610000.
Pages occupied by compressor:                 200000.
"""
    assert sl.parse_vm_stat(out) == 1_000_000 * 16384
    assert sl.parse_vm_stat("") is None


def test_parse_meminfo() -> None:
    assert sl.parse_meminfo("MemTotal:  1000 kB\nMemFree: 10 kB\nMemAvailable:  250 kB\n") == (750 * 1024, 1000 * 1024)
    assert sl.parse_meminfo("MemTotal:  1000 kB\n") is None  # kernels before 3.14


@pytest.mark.parametrize(
    ("battery", "icons", "want"),
    [
        ({"pct": 95, "charging": False, "left": 27960}, "nerd", "\U000f0079 95% 7h46m"),
        ({"pct": 33, "charging": False, "left": None}, "nerd", "\U000f007c 33%"),
        ({"pct": 3, "charging": False, "left": None}, "nerd", f"{sl.BATTERY_EMPTY} 3%"),
        ({"pct": 60, "charging": True, "left": None}, "nerd", f"{sl.BATTERY_CHARGING} 60%"),
        ({"pct": 15, "charging": False, "left": 600}, "emoji", "🪫 15% 10m"),
        ({"pct": 60, "charging": True, "left": None}, "emoji", "🔌 60%"),
    ],
)
def test_battery_seg(battery: dict, icons: str, want: str, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(sl, "ICONS", icons)
    assert strip(sl.battery_seg(battery)) == want


def test_battery_seg_low_is_red() -> None:
    assert sl.battery_seg({"pct": 15, "charging": False, "left": None}).startswith(sl.RED)
    assert sl.battery_seg({"pct": 90, "charging": False, "left": None}).startswith(sl.GREEN)


@pytest.fixture
def machine(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """A desktop (no battery) with 12 cores at load 3, 21.4G of 32G used, named Mac."""
    monkeypatch.setenv("XDG_CACHE_HOME", str(tmp_path))
    monkeypatch.delenv("COLUMNS", raising=False)
    monkeypatch.setattr(sl, "battery", lambda: None)
    monkeypatch.setattr(sl, "memory", lambda: (int(21.4 * 2**30), 32 * 2**30))
    monkeypatch.setattr(sl.os, "getloadavg", lambda: (3.0, 0, 0))
    monkeypatch.setattr(sl.os, "cpu_count", lambda: 12)
    monkeypatch.setattr(sl.socket, "gethostname", lambda: "Mac.lan")


MACHINE_LINE = f"{CPU} 25% │ {MEMORY} 21.4G/32G (67%) │ {HOST} Mac"


@pytest.mark.usefixtures("machine")
def test_render_main_machine_line(monkeypatch: pytest.MonkeyPatch) -> None:
    data = {"model": {"display_name": "Opus"}}
    assert strip(render_main(data, items=[])) == f"{ROBOT} Opus"  # opt-in: no line 3 by default
    monkeypatch.setattr(sl, "SHOW", {"host", "battery", "memory", "load"})
    # order is fixed; a desktop has no battery, so that segment is left out
    assert strip(render_main(data, items=[])).splitlines()[1] == MACHINE_LINE
    monkeypatch.setenv("COLUMNS", "500")
    # no line 2 to join: the machine segments simply are line 2
    assert strip(render_main(data, items=[])).splitlines()[1] == MACHINE_LINE


@pytest.mark.usefixtures("machine")
def test_render_main_machine_joins_line2_when_it_fits(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(sl, "SHOW", {"load", "memory", "host"})
    data = {"rate_limits": {"five_hour": {"used_percentage": 23}}}
    line2 = f"{CLOCK} 5h {F}{E * 4} 23%"
    assert strip(render_main(data, items=[])) == f"{line2}\n{MACHINE_LINE}"  # no COLUMNS: never merge
    merged = f"{line2} │ {MACHINE_LINE}"
    # 4 columns of margin, and each Nerd Font icon may take 2 cells: 5h, the bar's 5, cpu, memory, host
    need = sl.cells(merged) + 9 + 4
    monkeypatch.setenv("COLUMNS", str(need))
    assert strip(render_main(data, items=[])) == merged
    monkeypatch.setenv("COLUMNS", str(need - 1))
    assert strip(render_main(data, items=[])) == f"{line2}\n{MACHINE_LINE}"
    monkeypatch.setenv("COLUMNS", "wide")
    assert strip(render_main(data, items=[])) == f"{line2}\n{MACHINE_LINE}"


@pytest.mark.usefixtures("machine")
def test_only_battery_is_cached(monkeypatch: pytest.MonkeyPatch) -> None:
    calls: list[str] = []
    monkeypatch.setattr(sl, "battery", lambda: calls.append("battery") or {"pct": 50, "charging": True, "left": None})
    monkeypatch.setattr(sl, "memory", lambda: calls.append("memory") or (1, 2))
    monkeypatch.setattr(sl, "SHOW", {"battery", "memory"})
    sl.machine_line()
    sl.machine_line()
    assert calls == ["battery", "memory", "memory"]


def test_gib() -> None:
    assert (sl.gib(32 * 2**30), sl.gib(21.44 * 2**30), sl.gib(0.5 * 2**30)) == ("32G", "21.4G", "0.5G")


def test_load_seg_without_getloadavg(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delattr(sl.os, "getloadavg")  # Windows
    assert sl.load_seg() == ""
