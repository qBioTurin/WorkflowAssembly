#!/usr/bin/env cwl-runner
cwlVersion: v1.2
class: Workflow

requirements:
  SubworkflowFeatureRequirement: {}
  ScatterFeatureRequirement: {}

inputs:
  assemblies: File[]
  domain:
    type:
      type: enum
      symbols: [prokaryotic, eukaryotic]
  threads: int
  prot_seq: File?
  db_bakta: Directory?

outputs:
  proteins:
    type: File[]
    outputSource: assembly_evaluation/proteins
  bakta_dir:
    type: {type: array, items: ["null", Directory]}
    outputSource: assembly_evaluation/bakta_dir
  bakta_gff:
    type: {type: array, items: ["null", File]}
    outputSource: assembly_evaluation/bakta_gff
  bakta_fna:
    type: {type: array, items: ["null", File]}
    outputSource: assembly_evaluation/bakta_fna
  amrfinder_tsv:
    type: {type: array, items: ["null", File]}
    outputSource: assembly_evaluation/amrfinder_tsv
  amrfinder_faa:
    type: {type: array, items: ["null", File]}
    outputSource: assembly_evaluation/amrfinder_faa
  braker_gtf:
    type: {type: array, items: ["null", File]}
    outputSource: assembly_evaluation/braker_gtf
  braker_codingseq:
    type: {type: array, items: ["null", File]}
    outputSource: assembly_evaluation/braker_codingseq
  RM_consensi:
    type: {type: array, items: ["null", File]}
    outputSource: assembly_evaluation/RM_consensi
  TPSI_consensi:
    type: {type: array, items: ["null", File]}
    outputSource: assembly_evaluation/TPSI_consensi
  EDTA_consensi:
    type: {type: array, items: ["null", File]}
    outputSource: assembly_evaluation/EDTA_consensi
  masked_outputs:
    type: {type: array, items: ["null", Directory]}
    outputSource: assembly_evaluation/masked_outputs

steps:
  assembly_evaluation:
    run: cwl/prediction-only.cwl
    scatter: fasta
    in:
      fasta: assemblies
      domain: domain
      threads: threads
      prot_seq: prot_seq
      db_bakta: db_bakta
    out: [proteins, bakta_dir, bakta_gff, bakta_fna, amrfinder_tsv, amrfinder_faa, braker_gtf, braker_codingseq, RM_consensi, TPSI_consensi, EDTA_consensi, masked_outputs]
