"""Tests for Windows Task Scheduler auto-startup integration."""

from __future__ import annotations

import subprocess
from pathlib import Path
from xml.etree import ElementTree as ET

from mayakannan.core.startup import WindowsStartupManager, build_task_xml


def test_build_task_xml_uses_pythonw_autostart_and_battery_safe_settings(tmp_path: Path) -> None:
    xml_text = build_task_xml(
        working_dir=tmp_path,
        python_exe=Path(r"C:\Python313\pythonw.exe"),
    )
    root = ET.fromstring(xml_text.replace('encoding="UTF-16"', 'encoding="UTF-8"'))
    ns = {"t": "http://schemas.microsoft.com/windows/2004/02/mit/task"}

    assert root.find(".//t:LogonTrigger/t:Enabled", ns).text == "true"
    assert root.find(".//t:Settings/t:DisallowStartIfOnBatteries", ns).text == "false"
    assert root.find(".//t:Settings/t:StopIfGoingOnBatteries", ns).text == "false"
    assert root.find(".//t:Settings/t:MultipleInstancesPolicy", ns).text == "IgnoreNew"
    assert root.find(".//t:Actions/t:Exec/t:Command", ns).text == r"C:\Python313\pythonw.exe"
    assert "--autostart" in root.find(".//t:Actions/t:Exec/t:Arguments", ns).text


def test_startup_manager_enable_query_disable_with_mock_runner(tmp_path: Path) -> None:
    recorded: list[list[str]] = []
    installed = False

    def fake_runner(cmd: list[str]) -> subprocess.CompletedProcess[str]:
        nonlocal installed
        recorded.append(cmd)
        if "/Create" in cmd:
            installed = True
            return subprocess.CompletedProcess(cmd, 0, stdout="SUCCESS", stderr="")
        if "/Query" in cmd:
            return subprocess.CompletedProcess(cmd, 0 if installed else 1, stdout="", stderr="")
        if "/Delete" in cmd:
            installed = False
            return subprocess.CompletedProcess(cmd, 0, stdout="SUCCESS", stderr="")
        return subprocess.CompletedProcess(cmd, 1, stdout="", stderr="Unexpected")

    mgr = WindowsStartupManager(
        working_dir=tmp_path,
        task_name="MayaKannanTestTask",
        python_exe=Path(r"C:\Python313\pythonw.exe"),
        runner=fake_runner,
    )

    assert mgr.is_enabled() is False
    ok, _ = mgr.enable()
    assert ok is True
    assert mgr.is_enabled() is True
    assert any("/Create" in cmd and "/XML" in cmd for cmd in recorded)

    ok_del, _ = mgr.disable()
    assert ok_del is True
    assert mgr.is_enabled() is False
