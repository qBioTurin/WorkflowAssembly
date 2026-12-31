#!usr/bin/env cwl-runner
cwlVersion: v1.2
class: Workflow

requirements:
  InlineJavascriptRequirement: {}
  MultipleInputFeatureRequirement: {}
  SubworkflowFeatureRequirement: {}
  ScatterFeatureRequirement: {}

inputs:
  stop_after:
    type:
      type: enum
      symbols: [full, best-result, quickmerge]
    default: full
  fastq_directory: Directory
  asm_coverage: int?
  genome_size: string?
  threads: int
  min_coverage:
    type: int
    default: 8
  lineage: string
  kingdom: string
  domain:
    - type: enum
      symbols:
        - eukaryotic
        - prokaryotic
  prot_seq: File?
  seq_technology: 
    - type: enum
      symbols:
        - nanopore
        - pacbio
        - pacbio-hifi
  taxon: int
  db_bakta: Directory?

outputs:
  best_fasta:
    type:
      type: array
      items: ["null", File]
    outputSource: assembly_evaluation/best_fasta
  medaka_flye_out:
    type: File[]
    outputSource: assembly_evaluation/medaka_flye_out
  medaka_wtdbg2_out:
    type: File[]
    outputSource: assembly_evaluation/medaka_wtdbg2_out
  medaka_hifiasm_out:
    type: File[]
    outputSource: assembly_evaluation/medaka_hifiasm_out
  busco_results:
    type:
      type: array
      items:
        type: array
        items: ["null", File]
    outputSource: assembly_evaluation/busco_json
  bakta_dir:
    type:
      type: array
      items: ["null", Directory]
    outputSource: assembly_evaluation/bakta_dir
  evaluation-prediction:
    type:
      type: array
      items: ["null", File]
    outputSource: assembly_evaluation/evaluation-prediction
  braker_gtf:
    type:
      type: array
      items: ["null", File]
    outputSource: assembly_evaluation/braker_gtf
  proteins:
    type:
      type: array
      items: ["null", File]
    outputSource: assembly_evaluation/proteins
  interpro_result:
    type:
      type: array
      items: ["null", File]
    outputSource: assembly_evaluation/interpro_result
  quickmerge_out:
    type:
      type: array
      items:
        type: array
        items: File
    outputSource: assembly_evaluation/quickmerge_out
  braker_codingseq:
    type:
      type: array
      items: ["null", File]
    outputSource: assembly_evaluation/braker_codingseq
  enrichment:
    type:
      type: array
      items: ["null", File]
    outputSource: assembly_evaluation/enrichment
  summary:
    type:
      type: array
      items: ["null", File]
    outputSource: assembly_evaluation/summary
  report:
    type:
      type: array
      items: ["null", File]
    outputSource: assembly_evaluation/report
  reactome:
    type:
      type: array
      items: ["null", File]
    outputSource: assembly_evaluation/reactome
  RM_consensi:
    type:
      type: array
      items: ["null", File]
    outputSource: assembly_evaluation/RM_consensi
  TPSI_consensi:
    type:
      type: array
      items: ["null", File]
    outputSource: assembly_evaluation/TPSI_consensi
  EDTA_consensi:
    type:
      type: array
      items: ["null", File]
    outputSource: assembly_evaluation/EDTA_consensi
  masked_outputs:
    type:
      type: array
      items: ["null", Directory]
    outputSource: assembly_evaluation/masked_outputs
  antismash_dir:
    type:
      type: array
      items: ["null", Directory]
    outputSource: assembly_evaluation/antismash_dir
  amrfinder_tsv:
    type:
      type: array
      items: ["null", File]
    outputSource: assembly_evaluation/amrfinder_tsv
  amrfinder_faa:
    type:
      type: array
      items: ["null", File]
    outputSource: assembly_evaluation/amrfinder_faa

steps:
  validate-references:
    run: cwl/validateReferences.cwl
    in:
      stop_after: stop_after
      domain: domain
      prot_seq: prot_seq
      db_bakta: db_bakta
    out: [validated]
  zerothstep:
    run: cwl/zerothStepSingleEnd.cwl
    in:
      dir: fastq_directory
    out: [reads]
  assembly_evaluation:
    run: cwl/assembly_evaluation_geneprediction.cwl
    scatter: [fastq]
    in:
      stop_after: stop_after
      fastq: zerothstep/reads
      asm_coverage: asm_coverage
      genome_size: genome_size
      threads: threads
      min_coverage: min_coverage
      lineage: lineage
      kingdom: kingdom
      domain: domain
      prot_seq: prot_seq
      seq_technology: seq_technology
      taxon: taxon
      db_bakta: db_bakta
      _references_validated: validate-references/validated
    out: [medaka_flye_out, medaka_wtdbg2_out, medaka_hifiasm_out, busco_json, best_fasta, bakta_dir, evaluation-prediction, braker_gtf, proteins, interpro_result, quickmerge_out, braker_codingseq, enrichment, summary, report, reactome, RM_consensi, TPSI_consensi, EDTA_consensi, masked_outputs, antismash_dir, amrfinder_tsv, amrfinder_faa]
