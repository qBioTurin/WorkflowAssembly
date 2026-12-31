# WorkflowAssembly

Assembly and annotation workflow for long-read microbial genomes. The
repository can be run on its own: it does not require WorkflowService,
PostgreSQL, S3, or the web application.

## Requirements

- Python 3.11
- Node.js (the workflow contains CWL JavaScript expressions)
- StreamFlow
- access to a Slurm cluster configured in a StreamFlow YAML file

```bash
python3.11 -m venv .venv
. .venv/bin/activate
pip install streamflow
node --version
```

To update StreamFlow in an existing virtual environment, activate it and run
`python -m pip install --upgrade streamflow`. Check the installed release with
`streamflow version`.

Copy `streamflow.yml`, adapt its SSH, Slurm, work-directory, and service
settings to the target infrastructure, and keep it outside version control if
it contains site-specific information.

## Standalone launcher

`bin/assembly-run` validates the selected branch, creates an isolated run
workspace, writes `config.yml`, and starts StreamFlow. It includes only the
reference used by the selected domain in a full run (the default):

| Domain | Required reference | Not used |
| --- | --- | --- |
| `prokaryotic` | Bakta database | protein FASTA |
| `eukaryotic` | one protein FASTA | Bakta database |

### Gene prediction from existing assemblies

Use `--assemblies-directory` instead of `--fastq-directory` to run gene
prediction on existing assemblies. The launcher selects regular `.fa`,
`.fasta`, and `.fna` files directly inside the directory, case-insensitively;
it does not scan subdirectories or accept compressed FASTA files. Files are
processed in name order. Each assembly must have a distinct name before its
first dot, because the underlying tools use that prefix for their outputs.

For prokaryotes, this runs Bakta and AMRFinder:

```bash
bin/assembly-run \
  --assemblies-directory /data/assemblies/bacteria \
  --domain prokaryotic \
  --bakta-db /data/references/bakta \
  --streamflow-config /etc/workflow-assembly/streamflow.yml \
  --output ./results/bacteria-prediction
```

For eukaryotes, it runs transposon analysis and masking followed by BRAKER:

```bash
bin/assembly-run \
  --assemblies-directory /data/assemblies/fungi \
  --domain eukaryotic \
  --protein-fasta /data/references/proteins.fasta \
  --streamflow-config /etc/workflow-assembly/streamflow.yml \
  --output ./results/fungi-prediction
```

The results include predicted proteins and the domain-specific outputs from
each subworkflow, in the same order as the input file names. Assembly,
QuickMerge, BUSCO, antiSMASH, InterPro, enrichment, and post-processing are not
run. `--seq-technology`, `--lineage`, `--taxon`, `--genome-size`,
`--min-coverage`, `--asm-coverage`, `--kingdom`, and `--stop-after` are not used in this mode.
Reference transfer and `hpc-shared` work as in the full workflow;
`--prepare-only` is also available.

### Stop after QuickMerge, without evaluation

Use `--stop-after quickmerge` to run assembly, polishing, and QuickMerge, then
export all three polished assemblies (Flye, wtdbg2, hifiasm) and all six
QuickMerge candidates for each input. BUSCO, best-assembly selection, and
annotation are skipped. Omit `--bakta-db` and `--protein-fasta` in this mode.

```bash
bin/assembly-run \
  --stop-after quickmerge \
  --domain prokaryotic \
  --fastq-directory /data/reads/klebsiella \
  --seq-technology nanopore \
  --lineage enterobacterales \
  --taxon 570 \
  --streamflow-config /etc/workflow-assembly/streamflow.yml \
  --output ./results/klebsiella-assemblies
```

The output fields `medaka_flye_out`, `medaka_wtdbg2_out`,
`medaka_hifiasm_out`, and `quickmerge_out` contain the assemblies.
`best_fasta` and annotation outputs contain one `null` per input;
`busco_results` contains one array of nine `null` entries per input.
`--lineage` and `--taxon` remain required launcher arguments, but are unused
in this mode.

### Stop after assembly selection

Use `--stop-after best-result` to run assembly, polishing, QuickMerge, BUSCO,
and the existing best-assembly selection, then finish before annotation.
No Bakta database or protein reference is required; omit `--bakta-db` and
`--protein-fasta` in this mode.

```bash
bin/assembly-run \
  --stop-after best-result \
  --domain prokaryotic \
  --fastq-directory /data/reads/klebsiella \
  --seq-technology nanopore \
  --lineage enterobacterales \
  --taxon 570 \
  --streamflow-config /etc/workflow-assembly/streamflow.yml \
  --output ./results/klebsiella-assemblies
```

The final output directory contains the selected `best_fasta` for each input,
all three polished assemblies (Flye, wtdbg2, hifiasm), all QuickMerge candidates,
and their BUSCO JSON files. These remain available for later comparison.
The selection uses the existing `best-result` criteria; it does not replace
manual assessment. Annotation outputs are arrays of `null` entries, one per
input, because those steps are skipped. `--stop-after full` runs annotation
as well and is the default.

### Local reference transferred by StreamFlow

Use `transfer` when the reference exists on the machine that starts
StreamFlow. The reference is represented as a normal CWL `File` or `Directory`
and StreamFlow stages it to the compute deployment.

```bash
bin/assembly-run \
  --domain prokaryotic \
  --fastq-directory /data/reads/klebsiella \
  --seq-technology nanopore \
  --lineage enterobacterales \
  --taxon 570 \
  --bakta-db /data/references/bakta \
  --reference-mode transfer \
  --slurm-partition broadwell-booked \
  --slurm-reservation assembly \
  --streamflow-config /etc/workflow-assembly/streamflow.yml \
  --output ./results/klebsiella
```

### Reference already installed on the HPC

Use `hpc-shared` when compute nodes already see the reference path. The path is
passed as an opaque CWL string, so the launcher machine does not need to mount,
copy, or download the database.

```bash
bin/assembly-run \
  --domain eukaryotic \
  --fastq-directory /data/reads/candida \
  --seq-technology nanopore \
  --lineage ascomycota \
  --taxon 498019 \
  --protein-fasta /storage/data/uniprot/uniprotkb_ascomycota.fasta \
  --reference-mode hpc-shared \
  --slurm-partition broadwell-booked \
  --slurm-reservation assembly \
  --streamflow-config /etc/workflow-assembly/streamflow.yml \
  --output ./results/candida
```

The compute-side path must be visible with the same value inside the job and
inside the tool container. `hpc-shared` deliberately does not check it from
the launcher host.

The launcher invokes `/opt/adw/bin/adw` directly by default, which is the
validated mode on Mercurio. Use `--adw-launch srun` only on installations that
require it. `--slurm-partition` and `--slurm-reservation` rewrite the copied
service scripts for the run; pass `--slurm-reservation none` on a partition
without a reservation.

The wtdbg2 Slurm service records the container command's exit status on the
shared filesystem and returns it to Slurm, including when ADW reports success
after a tool failure. This applies to both wtdbg2 and wtpoa-cns. A failed
assembler stops the workflow; it is not silently omitted from the candidates.

Use `--prepare-only` to inspect the generated workspace without starting
StreamFlow. By default it is created next to the output as
`.OUTPUT_NAME.workflow-run`; use `--workspace` to choose another location.
Existing workspaces are never overwritten.

```bash
bin/assembly-run --help
python3.11 -m unittest discover -s tests -v
```

## Running the CWL directly

The canonical `workflow.cwl` keeps portable CWL `File`/`Directory` reference
types. `db_bakta` and `prot_seq` are optional at the top level, and the
`validate-references` step enforces the domain-specific requirement before any
assembly job starts. Consequently, a direct prokaryotic settings file should
omit `prot_seq`, while an eukaryotic one should omit `db_bakta`.

To stop after QuickMerge without evaluation when running CWL directly, add
`stop_after: quickmerge` to the settings file. Use `stop_after: best-result`
to include BUSCO and assembly selection. Omit both annotation references in
either mode. Omitting `stop_after` preserves the full workflow.

The checked-in `config.yml`, `streamflow.yml`, and `runStreamflow.sh` remain a
minimal direct-run example:

```bash
bash runStreamflow.sh
```

## Main inputs

- `genome_size`: optional expected genome size
- `asm_coverage`: optional Flye target coverage for initial disjointig assembly
- `fastq_directory`: directory containing FASTQ files
- `seq_technology`: `nanopore`, `pacbio`, or `pacbio-hifi`
- `threads`: number of threads
- `min_coverage`: legacy compatibility input, unused by the current assemblers
- `stop_after`: `full` (default), `best-result`, or `quickmerge`
- `lineage`: BUSCO lineage
- `kingdom`: kingdom used by the prokaryotic annotation branch
- `domain`: `prokaryotic` or `eukaryotic`
- `taxon`: taxonomy identifier
- `db_bakta`: Bakta database, only for `prokaryotic`
- `prot_seq`: protein FASTA, only for `eukaryotic`

## Main outputs

- polished assemblies from the configured assemblers
- QuickMerge assemblies in all execution modes
- BUSCO evaluations and selected `best_fasta` in `best-result` and `full` modes
- Bakta outputs for prokaryotic runs
- BRAKER and transposon-analysis outputs for eukaryotic runs
- InterPro, enrichment, summary, report, and Reactome outputs
