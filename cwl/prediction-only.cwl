#!/usr/bin/env cwl-runner
cwlVersion: v1.2
class: Workflow

requirements:
  SubworkflowFeatureRequirement: {}

inputs:
  fasta: File
  domain:
    type:
      type: enum
      symbols: [prokaryotic, eukaryotic]
  threads: int
  prot_seq: File?
  db_bakta: Directory?

outputs:
  proteins:
    type: File
    outputSource: geneprediction/proteins
  bakta_dir:
    type: Directory?
    outputSource: geneprediction/bakta_dir
  bakta_gff:
    type: File?
    outputSource: geneprediction/bakta_gff
  bakta_fna:
    type: File?
    outputSource: geneprediction/bakta_fna
  amrfinder_tsv:
    type: File?
    outputSource: geneprediction/amrfinder_tsv
  amrfinder_faa:
    type: File?
    outputSource: geneprediction/amrfinder_faa
  braker_gtf:
    type: File?
    outputSource: geneprediction/braker_gtf
  braker_codingseq:
    type: File?
    outputSource: geneprediction/braker_codingseq
  RM_consensi:
    type: File?
    outputSource: geneprediction/RM_consensi
  TPSI_consensi:
    type: File?
    outputSource: geneprediction/TPSI_consensi
  EDTA_consensi:
    type: File?
    outputSource: geneprediction/EDTA_consensi
  masked_outputs:
    type: Directory?
    outputSource: geneprediction/masked_outputs

steps:
  geneprediction:
    in:
      fasta: fasta
      domain: domain
      threads: threads
      prot_seq: prot_seq
      db_bakta: db_bakta
    out: [proteins, bakta_dir, bakta_gff, bakta_fna, amrfinder_tsv, amrfinder_faa, braker_gtf, braker_codingseq, RM_consensi, TPSI_consensi, EDTA_consensi, masked_outputs]
    run:
      class: Workflow
      requirements:
        InlineJavascriptRequirement: {}
        MultipleInputFeatureRequirement: {}
        SubworkflowFeatureRequirement: {}
      inputs:
        fasta: File
        domain:
          type:
            type: enum
            symbols: [prokaryotic, eukaryotic]
        threads: int
        prot_seq: File?
        db_bakta: Directory?
      outputs:
        proteins:
          type: File
          outputSource: [gene-prediction-eukaryotic/braker_aa, gene-prediction-prokaryotic/bakta_faa]
          pickValue: first_non_null
        bakta_dir:
          type: Directory?
          outputSource: gene-prediction-prokaryotic/bakta_dir
        bakta_gff:
          type: File?
          outputSource: gene-prediction-prokaryotic/bakta_gff
        bakta_fna:
          type: File?
          outputSource: gene-prediction-prokaryotic/bakta_fna
        amrfinder_tsv:
          type: File?
          outputSource: gene-prediction-prokaryotic/amrfinder_tsv
        amrfinder_faa:
          type: File?
          outputSource: gene-prediction-prokaryotic/amrfinder_faa
        braker_gtf:
          type: File?
          outputSource: gene-prediction-eukaryotic/braker_gtf
        braker_codingseq:
          type: File?
          outputSource: gene-prediction-eukaryotic/braker_codingseq
        RM_consensi:
          type: File?
          outputSource: gene-prediction-eukaryotic/RM_consensi
        TPSI_consensi:
          type: File?
          outputSource: gene-prediction-eukaryotic/TPSI_consensi
        EDTA_consensi:
          type: File?
          outputSource: gene-prediction-eukaryotic/EDTA_consensi
        masked_outputs:
          type: Directory?
          outputSource: gene-prediction-eukaryotic/masked_outputs
      steps:
        gene-prediction-eukaryotic:
          run: geneprediction-eukaryotic.cwl
          when: $(inputs._domain === "eukaryotic")
          in:
            fasta: fasta
            threads: threads
            prot_seq: prot_seq
            _domain: domain
          out: [braker_gtf, braker_aa, braker_codingseq, RM_consensi, TPSI_consensi, EDTA_consensi, masked_outputs]
        gene-prediction-prokaryotic:
          run: geneprediction-prokaryotic.cwl
          when: $(inputs._domain === "prokaryotic")
          in:
            fasta: fasta
            threads: threads
            db_bakta: db_bakta
            _domain: domain
          out: [bakta_dir, bakta_faa, bakta_gff, bakta_fna, amrfinder_tsv, amrfinder_faa]
