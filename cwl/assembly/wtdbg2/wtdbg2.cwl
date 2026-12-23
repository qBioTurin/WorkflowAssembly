#!/usr/bin/env cwl-runner
cwlVersion: v1.2
class: CommandLineTool

requirements:
  InlineJavascriptRequirement: {}
hints:
  ResourceRequirement:
    coresMax: $(inputs.threads)

baseCommand: ["wtdbg2"]

inputs: 
  fastq:
    doc: "FASTQ input files"
    type: File
    inputBinding:
      position: 8
      prefix: -i
  prefix:
    doc: "Assembly prefix"
    type: string?
    default: "assembly"
    inputBinding:
      position: 1
      prefix: -o
  genome_size:
    type: string
    inputBinding:
      position: 2
      prefix: -g
  threads:
    doc: ""
    type: int?
    default: 4
    inputBinding:
      position: 4
      prefix: -t

outputs:
  lay:
    doc: ""
    type: File
    outputBinding:
      glob: $(inputs.prefix).ctg.lay.gz
      outputEval: ${
        if (self.length !== 1) {
          throw new Error("wtdbg2 did not produce " + inputs.prefix + ".ctg.lay.gz for " + inputs.fastq.basename + "; check the wtdbg2 job log for a failed command.");
        }
        var nameParts = inputs.fastq.basename.split(".");
        self[0].basename = nameParts[0] + ".ctg.lay.gz";
        return self; }
