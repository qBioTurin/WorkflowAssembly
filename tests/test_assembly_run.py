import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path


REPO = Path(__file__).resolve().parent.parent
LAUNCHER = REPO / "bin" / "assembly-run"


class AssemblyRunTest(unittest.TestCase):
    def run_launcher(self, *arguments: str) -> subprocess.CompletedProcess[str]:
        return subprocess.run(
            [sys.executable, str(LAUNCHER), *arguments, "--prepare-only"],
            cwd=REPO,
            text=True,
            capture_output=True,
            check=False,
        )

    def base_arguments(self, root: Path, domain: str) -> list[str]:
        reads = root / "reads"
        reads.mkdir()
        return [
            "--domain",
            domain,
            "--fastq-directory",
            str(reads),
            "--seq-technology",
            "nanopore",
            "--lineage",
            "test-lineage",
            "--taxon",
            "1",
            "--output",
            str(root / "output"),
            "--workspace",
            str(root / "workspace"),
        ]

    def prediction_arguments(self, root: Path, domain: str) -> list[str]:
        assemblies = root / "assemblies"
        assemblies.mkdir()
        return [
            "--domain", domain,
            "--assemblies-directory", str(assemblies),
            "--output", str(root / "output"),
            "--workspace", str(root / "workspace"),
        ]

    def test_prediction_mode_prepares_fasta_inputs_and_references(self) -> None:
        for domain in ("prokaryotic", "eukaryotic"):
            for mode in ("transfer", "hpc-shared"):
                with self.subTest(domain=domain, mode=mode), tempfile.TemporaryDirectory() as temporary:
                    root = Path(temporary)
                    arguments = self.prediction_arguments(root, domain)
                    assemblies = root / "assemblies"
                    for name in ("b.FNA", "a.fasta", "ignored.txt", "compressed.fa.gz"):
                        (assemblies / name).write_text(">sequence\nACGT\n")
                    (assemblies / "nested").mkdir()
                    (assemblies / "nested" / "ignored.fa").write_text(">sequence\nACGT\n")
                    reference = root / "reference"
                    if domain == "prokaryotic":
                        reference.mkdir()
                        option, key, kind = "--bakta-db", "db_bakta", "Directory"
                    else:
                        reference.write_text(">protein\nM\n")
                        option, key, kind = "--protein-fasta", "prot_seq", "File"
                    result = self.run_launcher(*arguments, "--reference-mode", mode, option, str(reference))
                    self.assertEqual(result.returncode, 0, result.stderr)
                    workspace = root / "workspace"
                    config = json.loads((workspace / "config.yml").read_text())
                    self.assertEqual(
                        [Path(item["path"]).name for item in config["assemblies"]],
                        ["a.fasta", "b.FNA"],
                    )
                    self.assertEqual(config[key], str(reference) if mode == "hpc-shared" else {
                        "class": kind, "path": str(reference.resolve()),
                    })
                    self.assertNotIn("fastq_directory", config)
                    self.assertNotIn("lineage", config)
                    streamflow = (workspace / "streamflow.yml").read_text()
                    self.assertIn("file: prediction-workflow.cwl", streamflow)
                    self.assertIn("/assembly_evaluation/geneprediction/gene-prediction-prokaryotic/bakta", streamflow)
                    self.assertIn("/assembly_evaluation/geneprediction/gene-prediction-eukaryotic/transposon/edta", streamflow)
                    if mode == "hpc-shared":
                        self.assertIn("prot_seq: string?", (workspace / "prediction-workflow.cwl").read_text())
                        self.assertIn("db_bakta: string?", (workspace / "cwl" / "prediction-only.cwl").read_text())

    def test_prediction_rejects_empty_or_colliding_inputs(self) -> None:
        for names in ((), ("sample.fa", "sample.fasta"), ("sample.a.fa", "sample.b.fa")):
            with self.subTest(names=names), tempfile.TemporaryDirectory() as temporary:
                root = Path(temporary)
                arguments = self.prediction_arguments(root, "prokaryotic")
                for name in names:
                    (root / "assemblies" / name).write_text(">sequence\nACGT\n")
                result = self.run_launcher(*arguments, "--bakta-db", "/reference", "--reference-mode", "hpc-shared")
                self.assertEqual(result.returncode, 2)
                self.assertIn("conflicting names" if names else "contains no", result.stderr)
                self.assertFalse((root / "workspace").exists())

    def test_prediction_requires_domain_reference_and_rejects_assembly_options(self) -> None:
        for domain, option in (("prokaryotic", "--bakta-db"), ("eukaryotic", "--protein-fasta")):
            with self.subTest(domain=domain), tempfile.TemporaryDirectory() as temporary:
                root = Path(temporary)
                arguments = self.prediction_arguments(root, domain)
                (root / "assemblies" / "sample.fa").write_text(">sequence\nACGT\n")
                result = self.run_launcher(*arguments)
                self.assertEqual(result.returncode, 2)
                self.assertIn(f"{option} is required", result.stderr)
                result = self.run_launcher(*arguments, "--stop-after", "quickmerge")
                self.assertEqual(result.returncode, 2)
                self.assertIn("--stop-after is not used", result.stderr)
                for unused in (
                    ("--kingdom", "Bacteria"),
                    ("--min-coverage", "8"),
                    ("--asm-coverage", "40"),
                ):
                    result = self.run_launcher(*arguments, *unused)
                    self.assertEqual(result.returncode, 2)
                    self.assertIn(f"{unused[0]} is not used", result.stderr)

    def test_assembly_accepts_optional_asm_coverage(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            result = self.run_launcher(
                *self.base_arguments(root, "prokaryotic"),
                "--asm-coverage",
                "40",
                "--bakta-db",
                "/reference",
                "--reference-mode",
                "hpc-shared",
            )
            self.assertEqual(result.returncode, 0, result.stderr)
            config = json.loads((root / "workspace" / "config.yml").read_text())
            self.assertEqual(config["asm_coverage"], 40)

    def test_prokaryotic_transfer_contains_only_bakta(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            bakta = root / "bakta"
            bakta.mkdir()
            result = self.run_launcher(
                *self.base_arguments(root, "prokaryotic"),
                "--bakta-db",
                str(bakta),
            )
            self.assertEqual(result.returncode, 0, result.stderr)
            config = json.loads((root / "workspace" / "config.yml").read_text())
            self.assertIn("db_bakta", config)
            self.assertNotIn("prot_seq", config)
            self.assertEqual(config["db_bakta"]["class"], "Directory")
            bakta_sbatch = (root / "workspace" / "sbatch" / "bakta.sh").read_text()
            self.assertIn("/opt/adw/bin/adw run", bakta_sbatch)
            self.assertNotIn("srun /opt/adw/bin/adw", bakta_sbatch)
            self.assertEqual(config["stop_after"], "full")
            self.assertEqual(config["min_coverage"], 8)
            self.assertEqual(config["kingdom"], "Bacteria")

    def test_assembly_modes_need_no_annotation_reference(self) -> None:
        for stop_after in ("best-result", "quickmerge"):
            self.check_no_annotation_reference(stop_after)

    def check_no_annotation_reference(self, stop_after: str) -> None:
        for domain in ("prokaryotic", "eukaryotic"):
            for mode in ("transfer", "hpc-shared"):
                with self.subTest(stop_after=stop_after, domain=domain, mode=mode), tempfile.TemporaryDirectory() as temporary:
                    root = Path(temporary)
                    result = self.run_launcher(
                        *self.base_arguments(root, domain),
                        "--stop-after", stop_after,
                        "--reference-mode", mode,
                    )
                    self.assertEqual(result.returncode, 0, result.stderr)
                    workspace = root / "workspace"
                    config = json.loads((workspace / "config.yml").read_text())
                    self.assertEqual(config["stop_after"], stop_after)
                    self.assertNotIn("db_bakta", config)
                    self.assertNotIn("prot_seq", config)
                    metadata = json.loads((workspace / "run.json").read_text())
                    self.assertEqual(metadata["stopAfter"], stop_after)

    def test_assembly_modes_reject_unused_annotation_reference(self) -> None:
        for stop_after in ("best-result", "quickmerge"):
            with self.subTest(stop_after=stop_after), tempfile.TemporaryDirectory() as temporary:
                root = Path(temporary)
                result = self.run_launcher(
                    *self.base_arguments(root, "prokaryotic"),
                    "--stop-after", stop_after,
                    "--bakta-db", "/unused/reference",
                )
                self.assertEqual(result.returncode, 2)
                self.assertIn(f"not used with --stop-after {stop_after}", result.stderr)

    def test_full_workflow_still_requires_annotation_reference(self) -> None:
        for domain, option in (("prokaryotic", "--bakta-db"), ("eukaryotic", "--protein-fasta")):
            with self.subTest(domain=domain), tempfile.TemporaryDirectory() as temporary:
                root = Path(temporary)
                result = self.run_launcher(*self.base_arguments(root, domain))
                self.assertEqual(result.returncode, 2)
                self.assertIn(f"{option} is required", result.stderr)
                self.assertFalse((root / "workspace").exists())

    def test_eukaryotic_shared_contains_only_protein_path(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            remote_fasta = "/storage/references/uniprot/ascomycota.fasta"
            result = self.run_launcher(
                *self.base_arguments(root, "eukaryotic"),
                "--reference-mode",
                "hpc-shared",
                "--protein-fasta",
                remote_fasta,
            )
            self.assertEqual(result.returncode, 0, result.stderr)
            config = json.loads((root / "workspace" / "config.yml").read_text())
            self.assertEqual(config["prot_seq"], remote_fasta)
            self.assertNotIn("db_bakta", config)
            workflow = (root / "workspace" / "workflow.cwl").read_text()
            self.assertIn("prot_seq: string?", workflow)
            self.assertIn("db_bakta: string?", workflow)
            streamflow = (root / "workspace" / "streamflow.yml").read_text()
            self.assertIn("file: workflow.cwl", streamflow)
            self.assertIn("settings: config.yml", streamflow)

    def test_overrides_slurm_placement(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            bakta = root / "bakta"
            bakta.mkdir()
            result = self.run_launcher(
                *self.base_arguments(root, "prokaryotic"),
                "--bakta-db",
                str(bakta),
                "--slurm-partition",
                "test-partition",
                "--slurm-reservation",
                "none",
            )
            self.assertEqual(result.returncode, 0, result.stderr)
            sbatch = (root / "workspace" / "sbatch" / "bakta.sh").read_text()
            self.assertIn("#SBATCH --partition=test-partition", sbatch)
            self.assertNotIn("#SBATCH --reservation=", sbatch)

    def test_rejects_reference_for_the_other_domain(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            bakta = root / "bakta"
            bakta.mkdir()
            result = self.run_launcher(
                *self.base_arguments(root, "eukaryotic"),
                "--protein-fasta",
                str(root / "proteins.fasta"),
                "--bakta-db",
                str(bakta),
            )
            self.assertEqual(result.returncode, 2)
            self.assertIn("--bakta-db is not used", result.stderr)


if __name__ == "__main__":
    unittest.main()
