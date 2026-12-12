import json
import os
import shutil
import tempfile
import unittest

import cli


class ZunenvE2ETest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.mkdtemp(prefix="zunenv_ci_")

    def tearDown(self):
        shutil.rmtree(self.tmp, ignore_errors=True)

    def _write(self, rel, text):
        full = os.path.join(self.tmp, rel)
        os.makedirs(os.path.dirname(full), exist_ok=True)
        with open(full, "w", encoding="utf-8") as fh:
            fh.write(text)

    def test_polyglot_check_decide_scan_clear(self):
        self._write(
            "app.py",
            "import os\n"
            "from pydantic_settings import BaseSettings, SettingsConfigDict\n"
            "class Settings(BaseSettings):\n"
            "    model_config = SettingsConfigDict(env_prefix='APP_')\n"
            "    db_url: str\n"
            "    debug: bool = False\n"
            "os.environ['RUNTIME_WRITTEN'] = '1'\n"
            "secret = os.environ['MISSING_REQ']\n"
            "dyn = os.getenv(dynamic_key)\n",
        )
        self._write(
            "web.ts",
            "const api = import.meta.env.VITE_API_URL || 'http://localhost';\n"
            "const opt = process.env.OPT_FLAG ?? 'off';\n",
        )
        self._write(
            "main.rs",
            "fn main() { let _ = std::env::var(\"RUST_TOKEN\").unwrap(); }\n",
        )
        self._write(
            ".env.example",
            "APP_DB_URL=postgres://localhost/db\n"
            "APP_DEBUG=false\n"
            "VITE_API_URL=http://localhost\n"
            "OPT_FLAG=on\n"
            "RUST_TOKEN=dev\n",
        )
        self._write(
            "compose.yml",
            "services:\n"
            "  db:\n"
            "    image: postgres:15\n"
            "    environment:\n"
            "      - POSTGRES_PASSWORD=${DB_PASS}\n"
            "  web:\n"
            "    build: .\n"
            "    environment:\n"
            "      - APP_DB_URL=postgres://db/app\n",
        )
        self._write(
            ".github/workflows/ci.yml",
            "steps:\n  - env:\n      TOKEN: ${{ secrets.DEPLOY_TOKEN }}\n",
        )
        self._write("deploy.sh", "#!/bin/sh\necho $SECRET\n")

        res = cli.run_cli(["check", self.tmp, "--json"])
        self.assertEqual(res["exit_code"], 1)
        rep = json.loads(res["stdout"])
        by_fid = {v["finding_id"]: v["verdict"] for v in rep["verdicts"]}

        self.assertEqual(by_fid["app_runtime::APP_DB_URL"], "aligned")
        self.assertEqual(by_fid["app_runtime::RUST_TOKEN"], "aligned")
        self.assertEqual(by_fid["frontend_build::VITE_API_URL"], "aligned")
        self.assertEqual(by_fid["app_runtime::MISSING_REQ"], "missing_declaration")
        self.assertEqual(by_fid["app_runtime::APP_DEBUG"], "default_conflict")
        self.assertEqual(by_fid["app_runtime::OPT_FLAG"], "default_conflict")
        self.assertNotIn("app_runtime::RUNTIME_WRITTEN", by_fid)
        self.assertEqual(by_fid["ci::DEPLOY_TOKEN"], "undecided")
        self.assertEqual(by_fid["third_party_service::POSTGRES_PASSWORD"], "undecided")
        self.assertEqual(rep["third_party_consumed"], ["DB_PASS"])
        self.assertEqual(
            rep["coverage"]["unsupported"],
            [{"path": "deploy.sh", "rule": "unsupported_shell"}],
        )

        # decide & clear
        d_res = cli.run_cli(
            [
                "decide",
                self.tmp,
                "app_runtime::MISSING_REQ",
                "--status",
                "accepted",
                "--reason",
                "injected by k8s",
            ]
        )
        self.assertEqual(d_res["exit_code"], 0)
        rep2 = json.loads(cli.run_cli(["check", self.tmp, "--json"])["stdout"])
        self.assertEqual(rep2["summary"]["decided"], 1)

        c_res = cli.run_cli(["clear", self.tmp, "app_runtime::MISSING_REQ"])
        self.assertEqual(c_res["exit_code"], 0)
        rep3 = json.loads(cli.run_cli(["check", self.tmp, "--json"])["stdout"])
        self.assertEqual(rep3["summary"]["decided"], 0)

        # scan baseline & diff
        s_res = cli.run_cli(["scan", self.tmp])
        self.assertEqual(s_res["exit_code"], 0)
        rep4 = json.loads(cli.run_cli(["check", self.tmp, "--json"])["stdout"])
        self.assertEqual(rep4["baseline_diff"]["added"], [])
        self.assertEqual(rep4["baseline_diff"]["removed"], [])

    def test_stale_decision_is_counted(self):
        self._write("app.py", "import os\nx = os.environ['ONLY_READ']\n")
        res = cli.run_cli(["decide", self.tmp, "app_runtime::ONLY_READ",
                           "--status", "accepted", "--reason", "injected"])
        self.assertEqual(res["exit_code"], 0)
        rep = json.loads(cli.run_cli(["check", self.tmp, "--json"])["stdout"])
        self.assertEqual(rep["exit_code"], 0)
        self.assertEqual(rep["summary"]["decided"], 1)
        self.assertEqual(rep["summary"]["stale_decisions"], 0)

        # Changing the evidence invalidates the decision.
        self._write("app.py", "import os\nx = os.environ['ONLY_READ']  # moved\n")
        rep2 = json.loads(cli.run_cli(["check", self.tmp, "--json"])["stdout"])
        self.assertEqual(rep2["exit_code"], 1)
        self.assertEqual(rep2["summary"]["decided"], 1)
        self.assertEqual(rep2["summary"]["stale_decisions"], 1)
        self.assertEqual(rep2["stale_decisions"], 1)


if __name__ == "__main__":
    unittest.main()
