"""Exercise the real Windows PowerShell launcher with offline dummy secrets."""
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest

KIT = Path(__file__).resolve().parents[1]
SQL_DUMMY = "runner-test-sql-NOT-A-REAL-PASSWORD"
API_DUMMY = "runner-test-api-NOT-A-REAL-KEY"
PS = ["powershell.exe", "-NoProfile", "-NonInteractive", "-ExecutionPolicy", "Bypass"]
# A Python process launched by PowerShell 7 can inherit incompatible PS7 modules.
# Isolate these tests to the Windows PowerShell 5.1 module directory.
PS_ENV = os.environ.copy()
PS_ENV["PSModulePath"] = str(Path(os.environ.get("SystemRoot", "C:/Windows")) /
                            "System32/WindowsPowerShell/v1.0/Modules")

@unittest.skipUnless(os.name == "nt", "Windows DPAPI and PowerShell required")
class RunnerTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.temp = tempfile.TemporaryDirectory(prefix="runner-fixture-", dir=KIT / "tests")
        cls.root = Path(cls.temp.name)
        cls.addClassCleanup(cls.cleanup_fixture)
        shutil.copy2(KIT / "run-daily.ps1", cls.root / "run-daily.ps1")
        # This venv has no downloaded dependencies; its engine is an offline stub.
        subprocess.run([sys.executable, "-m", "venv", "--without-pip", str(cls.root / ".venv")],
                       check=True, capture_output=True, text=True, timeout=60)
        (cls.root / "config.json").write_text("{}", encoding="utf-8")
        stub = """import json, os, sys
from pathlib import Path
assert os.environ.get("ADHIGAM_SQL_PASSWORD") == "runner-test-sql-NOT-A-REAL-PASSWORD"
expected_key = None if {"--no-ai", "--check-only", "batch"} & set(sys.argv) else "runner-test-api-NOT-A-REAL-KEY"
assert os.environ.get("OPENAI_API_KEY") == expected_key
print("OK: args=" + json.dumps(sys.argv[1:]))
print("INFO: " + os.environ["ADHIGAM_SQL_PASSWORD"])
if expected_key:
    print("INFO: " + expected_key)
print("hidden-stderr-marker " + os.environ["ADHIGAM_SQL_PASSWORD"], file=sys.stderr)
if Path("return-two").exists():
    print("WARN: Stub needs manual review.")
    raise SystemExit(2)
"""
        (cls.root / "daily_pack.py").write_text(stub, encoding="utf-8")
        prepare = r"""$ErrorActionPreference = 'Stop'
$identity = [Security.Principal.WindowsIdentity]::GetCurrent()
try {
    $sql = ConvertTo-SecureString 'runner-test-sql-NOT-A-REAL-PASSWORD' -AsPlainText -Force
    $api = ConvertTo-SecureString 'runner-test-api-NOT-A-REAL-KEY' -AsPlainText -Force
    $record = @{
        windows_user_sid = $identity.User.Value
        sql_password_dpapi = ConvertFrom-SecureString $sql
        openai_api_key_dpapi = ConvertFrom-SecureString $api
    } | ConvertTo-Json
    [IO.File]::WriteAllText((Join-Path $PSScriptRoot 'secrets.local.json'), $record)
} finally {
    if ($null -ne $sql) { $sql.Dispose() }
    if ($null -ne $api) { $api.Dispose() }
    $identity.Dispose()
}
"""
        (cls.root / "prepare.ps1").write_text(prepare, encoding="utf-8")
        preparation = subprocess.run(PS + ["-File", str(cls.root / "prepare.ps1")],
                       capture_output=True, text=True, timeout=30, env=PS_ENV)
        if preparation.returncode:
            raise AssertionError("Dummy DPAPI setup failed: " + preparation.stderr)
        cls.encrypted_fixture = (cls.root / "secrets.local.json").read_bytes()

    @classmethod
    def cleanup_fixture(cls):
        assert cls.root.resolve().is_relative_to((KIT / "tests").resolve())
        cls.temp.cleanup()

    def setUp(self):
        (self.root / "secrets.local.json").write_bytes(self.encrypted_fixture)
        (self.root / "return-two").unlink(missing_ok=True)

    def run_wrapper(self, *args):
        result = subprocess.run(PS + ["-File", str(self.root / "run-daily.ps1"), *args],
                                cwd=self.root, capture_output=True, text=True, timeout=30, env=PS_ENV)
        visible = result.stdout + result.stderr
        for log in (self.root / "logs").glob("*.log"):
            visible += log.read_text(encoding="utf-8-sig")
        for sensitive in (SQL_DUMMY, API_DUMMY, "hidden-stderr-marker"):
            self.assertNotIn(sensitive, visible)
        return result

    def test_default_launch_and_secret_redaction(self):
        result = self.run_wrapper()
        self.assertEqual(result.returncode, 0, result.stdout)
        self.assertIn('OK: args=["--mode", "live"]', result.stdout)
        self.assertIn("[REDACTED]", result.stdout)

    def test_all_switches_forwarded_including_refresh(self):
        result = self.run_wrapper("-CheckOnly", "-NoAi", "-Video", "-Refresh")
        self.assertEqual(result.returncode, 0, result.stdout)
        self.assertIn('OK: args=["--mode", "live", "--check-only", "--no-ai", "--video", "--refresh"]',
                      result.stdout)

    def test_kind_is_forwarded_and_batch_gets_no_api_key(self):
        result = self.run_wrapper("-Kind", "batch")
        self.assertEqual(result.returncode, 0, result.stdout)
        self.assertIn('OK: args=["--mode", "live", "--kind", "batch"]', result.stdout)
        result = self.run_wrapper("-Kind", "news", "-NoAi", "-Refresh")
        self.assertEqual(result.returncode, 0, result.stdout)
        self.assertIn('OK: args=["--mode", "live", "--no-ai", "--refresh", "--kind", "news"]', result.stdout)

    def test_invalid_kind_is_rejected_before_launch(self):
        result = self.run_wrapper("-Kind", "promo")
        self.assertNotEqual(result.returncode, 0)
        self.assertNotIn("OK: args=", result.stdout)

    def test_invalid_json_has_safe_stage_message(self):
        (self.root / "secrets.local.json").write_text("broken " + SQL_DUMMY, encoding="utf-8")
        result = self.run_wrapper()
        self.assertEqual(result.returncode, 1)
        self.assertIn("Could not read secrets.local.json", result.stdout)

    def test_invalid_dpapi_has_safe_stage_message(self):
        record = json.loads(self.encrypted_fixture.decode())
        record["sql_password_dpapi"] = SQL_DUMMY
        (self.root / "secrets.local.json").write_text(json.dumps(record), encoding="utf-8")
        result = self.run_wrapper()
        self.assertEqual(result.returncode, 1)
        self.assertIn("Could not decrypt the SQL password", result.stdout)

    def test_child_pending_exit_code_is_preserved(self):
        (self.root / "return-two").touch()
        result = self.run_wrapper("-NoAi")
        self.assertEqual(result.returncode, 2, result.stdout)
        self.assertIn("WARN: Stub needs manual review.", result.stdout)
        self.assertIn("INFO: Awaiting reviewed inputs (exit code 2).", result.stdout)
        self.assertIn("batch-approvals.json", result.stdout)
        self.assertNotIn("Generator failed", result.stdout)

if __name__ == "__main__":
    unittest.main()
