#!usr/bin/env cwl-runner
cwlVersion: v1.2
class: Workflow

requirements:
  InlineJavascriptRequirement: {}
  MultipleInputFeatureRequirement: {}
  SubworkflowFeatureRequirement: {}
  ScatterFeatureRequirement: {}
  StepInputExpressionRequirement: {}

inputs:
  fastq: File
  asm_coverage: int?
  genome_size: string
  threads: int
  min_coverage: int
  seq_technology: 
    - type: enum
      symbols:
        - nanopore
        - pacbio
        - pacbio-hifi

outputs:
  medaka_flye_out:
    type: File
    outputSource: flye/contigs
  medaka_wtdbg2_out:
    type: File
    outputSource: wtdbg2/contigs
  medaka_hifiasm_out:
    type: File
    outputSource: hifiasm/contigs
  quickmerge_out:
    type: File[]
    outputSource: quickmerge/quickmerge-contigs

steps:
  flye:
    run: assembly/flyeWorkflow.cwl
    in:
      fastq: fastq
      asm_coverage: asm_coverage
      genome_size: genome_size
      seq_technology: seq_technology
      threads: threads
    out: [contigs]
  wtdbg2:
    run: assembly/wtdbg2Workflow.cwl
    in:
      fastq: fastq
      threads: threads
      genome_size: genome_size
    out: [contigs]
  hifiasm:
    run: assembly/hifiasmWorkflow.cwl
    in:
      fastq: fastq
      threads: threads
      seq_technology: seq_technology
    out: [contigs]
  quickmerge:
    run: assembly/quickmerge-wrapper.cwl
    in:
        items: [wtdbg2/contigs, flye/contigs, hifiasm/contigs]
    out: [quickmerge-contigs]
