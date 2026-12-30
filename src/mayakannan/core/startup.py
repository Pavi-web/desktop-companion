"""Windows Task Scheduler integration for per-user session auto-startup."""

from __future__ import annotations

import logging
import subprocess
import sys
import tempfile
from pathlib import Path
from typing import Callable
from xml.sax.saxutils import escape

from mayakannan.config import TASK_SCHEDULER_NAME

logger = logging.getLogger(__name__)

CommandRunner = Callable[[list[str]], subprocess.CompletedProcess[str]]


def resolve_pythonw_executable(executable: str | None = None) -> Path:
    """Prefer pythonw.exe next to the current interpreter so no console flashes."""
    current = Path(executable or sys.executable)
    candidate = current.with_name("pythonw.exe")
    if candidate.exists():
        return candidate
    return current


def build_task_xml(
    *,
    working_dir: Path,
    python_exe: Path | None = None,
    module_name: str = "mayakannan",
    delay: str = "PT10S",
    description: str = "Starts MayaKannan silently at user logon for Pavi.",
) -> str:
    """Generate a Windows Task Scheduler v1.2 XML definition for logon startup."""
    exe = escape(str(python_exe or resolve_pythonw_executable()))
    args = escape(f"-m {module_name} --autostart")
    cwd = escape(str(working_dir.resolve()))
    desc = escape(description)
    safe_delay = escape(delay)

    return f"""<?xml version="1.0" encoding="UTF-16"?>
<Task version="1.2" xmlns="http://schemas.microsoft.com/windows/2004/02/mit/task">
  <RegistrationInfo>
    <Description>{desc}</Description>
  </RegistrationInfo>
  <Triggers>
    <LogonTrigger>
      <Enabled>true</Enabled>
      <Delay>{safe_delay}</Delay>
    </LogonTrigger>
  </Triggers>
  <Principals>
    <Principal id="Author">
      <LogonType>InteractiveToken</LogonType>
      <RunLevel>LeastPrivilege</RunLevel>
    </Principal>
  </Principals>
  <Settings>
    <MultipleInstancesPolicy>IgnoreNew</MultipleInstancesPolicy>
    <DisallowStartIfOnBatteries>false</DisallowStartIfOnBatteries>
    <StopIfGoingOnBatteries>false</StopIfGoingOnBatteries>
    <AllowHardTerminate>true</AllowHardTerminate>
    <StartWhenAvailable>true</StartWhenAvailable>
    <RunOnlyIfNetworkAvailable>false</RunOnlyIfNetworkAvailable>
    <AllowStartOnDemand>true</AllowStartOnDemand>
    <Enabled>true</Enabled>
    <Hidden>false</Hidden>
    <ExecutionTimeLimit>PT0S</ExecutionTimeLimit>
    <Priority>7</Priority>
  </Settings>
  <Actions Context="Author">
    <Exec>
      <Command>{exe}</Command>
      <Arguments>{args}</Arguments>
      <WorkingDirectory>{cwd}</WorkingDirectory>
    </Exec>
  </Actions>
</Task>
"""


def _default_runner(cmd: list[str]) -> subprocess.CompletedProcess[str]:
    creationflags = getattr(subprocess, "CREATE_NO_WINDOW", 0)
    return subprocess.run(
        cmd,
        capture_output=True,
        text=True,
        check=False,
        creationflags=creationflags,
    )


class WindowsStartupManager:
    """Registers, queries, and removes MayaKannan's Windows Task Scheduler job."""

    def __init__(
        self,
        *,
        working_dir: Path,
        task_name: str = TASK_SCHEDULER_NAME,
        python_exe: Path | None = None,
        runner: CommandRunner | None = None,
    ) -> None:
        self.working_dir = working_dir
        self.task_name = task_name
        self.python_exe = python_exe or resolve_pythonw_executable()
        self._runner = runner or _default_runner

    def is_supported(self) -> bool:
        return sys.platform == "win32"

    def enable(self) -> tuple[bool, str]:
        """Create or update the logon task in Windows Task Scheduler."""
        xml = build_task_xml(
            working_dir=self.working_dir,
            python_exe=self.python_exe,
        )
        tmp_path: Path | None = None
        try:
            with tempfile.NamedTemporaryFile(
                mode="w",
                encoding="utf-16",
                suffix=".xml",
                prefix="mayakannan_task_",
                delete=False,
            ) as tmp:
                tmp.write(xml)
                tmp_path = Path(tmp.name)

            cmd = ["schtasks", "/Create", "/F", "/TN", self.task_name, "/XML", str(tmp_path)]
            result = self._runner(cmd)
            if result.returncode == 0:
                logger.info("Registered Windows Task Scheduler task %s.", self.task_name)
                return True, f"Auto-startup enabled ({self.task_name})."
            msg = (result.stderr or result.stdout or "Unknown schtasks error").strip()
            logger.warning("Failed to register task %s: %s", self.task_name, msg)
            return False, msg
        except OSError as exc:
            logger.warning("Unable to invoke schtasks: %s", exc)
            return False, str(exc)
        finally:
            if tmp_path is not None:
                tmp_path.unlink(missing_ok=True)

    def disable(self) -> tuple[bool, str]:
        """Delete the logon task from Windows Task Scheduler if present."""
        try:
            cmd = ["schtasks", "/Delete", "/F", "/TN", self.task_name]
            result = self._runner(cmd)
            if result.returncode == 0:
                logger.info("Removed Windows Task Scheduler task %s.", self.task_name)
                return True, "Auto-startup disabled."
            msg = (result.stderr or result.stdout or "").strip()
            if "cannot find" in msg.lower() or "does not exist" in msg.lower():
                return True, "Auto-startup already disabled."
            return False, msg or "Failed to remove scheduled task."
        except OSError as exc:
            return False, str(exc)

    def is_enabled(self) -> bool:
        """Return True if the scheduled task currently exists."""
        try:
            result = self._runner(["schtasks", "/Query", "/TN", self.task_name])
            return result.returncode == 0
        except OSError:
            return False
