"""Exercise the real CWL graph with small local substitutes for external tools.

Run with cwltool or StreamFlow installed. No containers, cluster or genome
databases are needed; tools beyond each stop point fail if executed.
"""

import importlib.util
import json
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path


REPO = Path(__file__).resolve().parent.parent
HAS_YAML = importlib.util.find_spec("ruamel") is not None
if HAS_YAML:
    from ruamel.yaml import YAML


@unittest.skipUnless(HAS_YAML, "Install cwltool or StreamFlow for CWL execution tests")
class WorkflowModesTest(unittest.TestCase):
    def prepare(self, root: Path, mode: str, domain: str, *, genome_size: bool = True) -> Path:
        yaml = YAML(typ="safe")
        shutil.copytree(REPO / "cwl", root / "cwl")
        shutil.copy2(REPO / "workflow.cwl", root / "workflow.cwl")
        reads = root / "reads"
        reads.mkdir()
        for sample in ("sample_a", "sample_b"):
            (reads / f"{sample}.fastq").write_text("@read\nACGT\n+\nIIII\n")
        settings = {
            "fastq_directory": {"class": "Directory", "path": str(reads)},
            "threads": 1, "seq_technology": "nanopore", "lineage": "test",
            "domain": domain, "kingdom": "Bacteria", "taxon": 1,
        }
        if genome_size:
            settings["genome_size"] = "5m"
        if mode != "full":
            settings["stop_after"] = mode
        # Leave stop_after unset for full runs to verify the default.
        if mode == "full":
            if domain == "prokaryotic":
                settings["db_bakta"] = {"class": "Directory", "path": str(reads)}
            else:
                settings["prot_seq"] = {"class": "File", "path": str(reads / "sample_a.fastq")}
        (root / "settings.json").write_text(json.dumps(settings))

        subworkflow = root / "cwl" / "assembly_evaluation_geneprediction.cwl"
        graph = yaml.load(subworkflow.read_text())
        annotation_steps = {
            "geneprediction", "evaluation-prediction", "clean-proteins",
            "interpro", "go_enrich", "postprocessing",
        }
        for name, step in graph["steps"].items():
            tool = yaml.load((subworkflow.parent / step["run"]).read_text())
            outputs = {key: value["type"] for key, value in tool["outputs"].items()}
            inputs = {}
            for key, value in tool["inputs"].items():
                inputs[key] = (
                    {k: v for k, v in value.items() if k in ("type", "default")}
                    if isinstance(value, dict) else value
                )
            if ((name in annotation_steps and mode != "full") or
                    (name in {"evaluation", "best-result"} and mode == "quickmerge")):
                expression = '${ throw new Error("Step must be skipped in this mode"); }'
            else:
                expression = self.expression(name, outputs)
            step["run"] = {
                "class": "ExpressionTool",
                "requirements": {"InlineJavascriptRequirement": {}},
                "inputs": inputs, "outputs": outputs, "expression": expression,
            }
        with subworkflow.open("w") as target:
            yaml.dump(graph, target)
        streamflow = {
            "version": "v1.0",
            "database": {"type": "sqlite", "config": {"connection": str(root / "runs.db")}},
            "workflows": {"test": {"type": "cwl", "config": {
                "file": "workflow.cwl", "settings": "settings.json",
                "docker": [{"step": "/", "deployment": {"type": "none", "config": {}}}],
            }}},
        }
        (root / "streamflow.json").write_text(json.dumps(streamflow))
        return root / "workflow.cwl"

    def expression(self, step: str, outputs: dict) -> str:
        if step == "lrge":
            return '${ return {genome_size: "5m"}; }'
        prefix = {
            "assembly": "inputs.fastq.basename",
            "geneprediction": "inputs.fasta.basename",
            "evaluation-prediction": "inputs.fasta.basename",
            "clean-proteins": "inputs.input_file.basename",
            "interpro": "inputs.proteins.basename",
            "go_enrich": "inputs.aminoacid.basename",
            "postprocessing": "inputs.aminoacid.basename",
        }.get(step, json.dumps(step))
        values = {}
        for name, kind in outputs.items():
            if step == "assembly" and name == "quickmerge_out":
                values[name] = f"[0,1,2,3,4,5].map(function(i) {{ return file({prefix} + '_merge_' + i); }})"
            elif kind == "File[]":
                values[name] = f"[file({prefix} + '_{name}')]"
            elif kind in ("Directory", "Directory?") or (isinstance(kind, list) and "Directory" in kind):
                values[name] = '{class: "Directory", basename: ' + prefix + ' + "_' + name + '", listing: []}'
            else:
                values[name] = f"file({prefix} + '_{name}')"
        if step == "evaluation":
            values = {"busco_json": "file(inputs.fasta.basename + '_busco')"}
        check = ""
        if step == "best-result":
            check = 'if (inputs.fasta.length !== 9 || inputs.json.length !== 9) { throw new Error("Missing assembly candidates or BUSCO results"); }'
            values = {"best_fasta": "file(inputs.fasta[0].basename + '_best')"}
        entries = ",".join(json.dumps(key) + ":" + value for key, value in values.items())
        return '${ function file(name) { return {class: "File", basename: name + ".fasta", contents: ">test\\nACGT\\n"}; } ' + check + " return {" + entries + "}; }"

    def run_graph(self, root: Path, engine: str) -> subprocess.CompletedProcess:
        executable = str(Path(sys.executable).parent / engine)
        if engine == "cwltool":
            command = [executable, "--no-container", "--outdir",
                       str(root / "output"), str(root / "workflow.cwl"), str(root / "settings.json")]
        else:
            command = [executable, "run", "--quiet", "--outdir",
                       str(root / "output"), str(root / "streamflow.json")]
        return subprocess.run(command, cwd=root, text=True, capture_output=True, timeout=90)

    def test_execution_modes(self) -> None:
        for engine in ("cwltool", "streamflow"):
            if importlib.util.find_spec(engine) is None:
                continue
            for mode in ("quickmerge", "best-result", "full"):
                for domain in ("prokaryotic", "eukaryotic"):
                    with self.subTest(engine=engine, mode=mode, domain=domain), tempfile.TemporaryDirectory() as temporary:
                        root = Path(temporary)
                        self.prepare(root, mode, domain, genome_size=(domain == "prokaryotic"))
                        result = self.run_graph(root, engine)
                        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
                        # Both runners print a JSON output object (StreamFlow can prepend logs).
                        start = result.stdout.index("{")
                        output = json.loads(result.stdout[start:])
                        self.assertEqual([len(x) for x in output["quickmerge_out"]], [6, 6])
                        polished = {"medaka_flye_out", "medaka_wtdbg2_out", "medaka_hifiasm_out"}
                        for key in polished:
                            self.assertEqual(len(output[key]), 2)
                        assembly_outputs = polished | {"quickmerge_out", "busco_results"}
                        if mode == "quickmerge":
                            self.assertEqual(output["busco_results"], [[None] * 9, [None] * 9])
                        else:
                            self.assertEqual(len(output["best_fasta"]), 2)
                            self.assertTrue(all(output["best_fasta"]))
                            self.assertEqual([len(x) for x in output["busco_results"]], [9, 9])
                            self.assertTrue(all(x for sample in output["busco_results"] for x in sample))
                            assembly_outputs.add("best_fasta")
                        if mode != "full":
                            for key in output.keys() - assembly_outputs:
                                self.assertEqual(output[key], [None, None], key)
                        else:
                            self.assertTrue(all(output["proteins"]))
                            self.assertTrue(all(output["report"]))
                        assemblies = [item for key in polished for item in output[key]]
                        assemblies.extend(item for sample in output["quickmerge_out"] for item in sample)
                        assemblies.extend(item for item in output["best_fasta"] if item)
                        for assembly in assemblies:
                            self.assertTrue(list((root / "output").rglob(assembly["basename"])))

    def test_direct_full_run_rejects_missing_reference(self) -> None:
        for engine in ("cwltool", "streamflow"):
            if importlib.util.find_spec(engine) is None:
                continue
            with self.subTest(engine=engine), tempfile.TemporaryDirectory() as temporary:
                root = Path(temporary)
                self.prepare(root, "best-result", "prokaryotic")
                settings = json.loads((root / "settings.json").read_text())
                settings.pop("stop_after")
                (root / "settings.json").write_text(json.dumps(settings))
                result = self.run_graph(root, engine)
                self.assertNotEqual(result.returncode, 0)
                self.assertIn("requires db_bakta", result.stdout + result.stderr)


if __name__ == "__main__":
    unittest.main()
