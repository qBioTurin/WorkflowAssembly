"""Check real service-script execution with an ADW substitute that hides errors."""

import os
import importlib.util
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path


REPO = Path(__file__).resolve().parent.parent


class Wtdbg2ServiceTest(unittest.TestCase):
    def run_service(self, command: str, *, adw_status: int = 0, skip: bool = False):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            reads = root / "reads"
            reads.mkdir()
            workspace = root / "workspace"
            prepared = subprocess.run(
                [sys.executable, str(REPO / "bin" / "assembly-run"),
                 "--domain", "eukaryotic", "--stop-after", "best-result",
                 "--fastq-directory", str(reads), "--seq-technology", "nanopore",
                 "--lineage", "test", "--taxon", "1", "--output", str(root / "output"),
                 "--workspace", str(workspace), "--prepare-only"],
                text=True, capture_output=True, check=False,
            )
            self.assertEqual(prepared.returncode, 0, prepared.stderr)

            mock = root / "mock-adw"
            mock.write_text(
                '#!/bin/bash\n'
                'while [ "$#" -gt 0 ]; do\n'
                '  if [ "$1" = "-c" ]; then command=$2; shift 2; else shift; fi\n'
                'done\n'
                'if [ "$MOCK_SKIP" = "0" ]; then /bin/bash -c "$command"; fi\n'
                'exit "$MOCK_ADW_STATUS"\n'
            )
            mock.chmod(0o700)
            service = workspace / "sbatch" / "wtdbg2.sh"
            content = service.read_text()
            self.assertNotIn("srun /opt/adw/bin/adw", content)
            content = content.replace("/opt/adw/bin/adw", str(mock))
            content = content.replace("{{streamflow_command}}", command)
            service.write_text(content)
            # A quoted working directory also exercises the generated command path.
            job_dir = root / "job's directory"
            job_dir.mkdir()
            result = subprocess.run(
                ["/bin/bash", str(service)], cwd=job_dir,
                env={**os.environ, "MOCK_ADW_STATUS": str(adw_status), "MOCK_SKIP": str(int(skip))},
                text=True, capture_output=True, check=False, timeout=15,
            )
            self.assertEqual(list(job_dir.glob(".wtdbg2-command.*")), [])
            output = (job_dir / "result.txt").read_text() if (job_dir / "result.txt").exists() else None
            return result, output

    def test_success_and_shell_quoting(self):
        result, output = self.run_service('printf "%s\\n" "a single quote: \'" > result.txt')
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(output, "a single quote: '\n")

    def test_propagates_tool_failure_when_adw_returns_zero(self):
        result, _ = self.run_service("exit 139")
        self.assertEqual(result.returncode, 139, result.stderr)
        self.assertIn("container command failed with exit 139 (ADW exit 0)", result.stderr)

    def test_propagates_pipeline_failure(self):
        result, _ = self.run_service("false | cat")
        self.assertEqual(result.returncode, 1, result.stderr)
        self.assertIn("container command failed with exit 1", result.stderr)

    def test_rejects_missing_container_status(self):
        result, _ = self.run_service("true", skip=True)
        self.assertEqual(result.returncode, 1, result.stderr)
        self.assertIn("did not record its exit status", result.stderr)

    def test_preserves_adw_failure_with_successful_tool(self):
        result, _ = self.run_service("true", adw_status=42)
        self.assertEqual(result.returncode, 42, result.stderr)

    def test_preserves_adw_failure_without_container_status(self):
        result, _ = self.run_service("true", adw_status=43, skip=True)
        self.assertEqual(result.returncode, 43, result.stderr)

    @unittest.skipUnless(importlib.util.find_spec("cwltool"), "Install cwltool for output collection tests")
    def test_cwl_outputs_and_missing_output_errors(self):
        cases = (
            ("wtdbg2", "fastq", "IS1.fastq.gz", "assembly.ctg.lay.gz", "IS1.ctg.lay.gz"),
            ("wtpoa-cns", "lay", "IS1.ctg.lay.gz", "assembly.fasta", "IS1_wtdbg2.fasta"),
        )
        for tool, input_name, filename, generated, exported in cases:
            for produce_output in (True, False):
                with self.subTest(tool=tool, produce_output=produce_output), tempfile.TemporaryDirectory() as temporary:
                    root = Path(temporary)
                    source = root / filename
                    source.write_text("test input\n")
                    binary = root / tool
                    binary.write_text(
                        "#!/bin/bash\n" +
                        (f"printf 'test output\\n' > {generated}\n" if produce_output else "exit 0\n")
                    )
                    binary.chmod(0o700)
                    settings = {input_name: {"class": "File", "path": str(source)}, "threads": 1}
                    if tool == "wtdbg2":
                        settings["genome_size"] = "13.4m"
                    (root / "settings.json").write_text(json.dumps(settings))
                    result = subprocess.run(
                        [str(Path(sys.executable).parent / "cwltool"), "--no-container",
                         "--outdir", str(root / "output"),
                         str(REPO / "cwl" / "assembly" / "wtdbg2" / f"{tool}.cwl"),
                         str(root / "settings.json")],
                        cwd=root, env={**os.environ, "PATH": str(root) + os.pathsep + os.environ["PATH"]},
                        text=True, capture_output=True, check=False, timeout=30,
                    )
                    if produce_output:
                        self.assertEqual(result.returncode, 0, result.stderr)
                        self.assertTrue((root / "output" / exported).is_file())
                    else:
                        self.assertNotEqual(result.returncode, 0)
                        self.assertIn(f"{tool} did not produce", result.stderr)
                        self.assertNotIn("Cannot set properties of undefined", result.stderr)


if __name__ == "__main__":
    unittest.main()
