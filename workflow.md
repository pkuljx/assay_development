# Drug Discovery Playbook Generator Skill

## Overview

### Goal

Build an AI Agent / Skill that can automatically extract and organize:

- Experimental methods
- Experimental conditions
- Computational workflows
- Source code repositories
- Databases
- SOP-like protocols

from scientific literature, patents, supplementary materials, GitHub repositories, and public databases.

The final objective is to generate a complete, target-centric experimental roadmap that supports:

```text
Target Discovery
→ Hit Identification
→ Hit Validation
→ Lead Optimization
→ Candidate Selection
→ PCC
```

for both:

- Wet Lab Experiments
- Dry Lab / Computational Methods

---

# Overall Architecture

```text
User Query
    │
    ▼
Target Understanding Agent
    │
    ▼
Literature Mining Agent
    │
    ▼
Method Extraction Agent
    │
    ├── Wet Lab Extraction
    │
    └── Dry Lab Extraction
    │
    ▼
Knowledge Graph Builder
    │
    ▼
Experiment Recommendation Engine
    │
    ▼
Development Planner Agent
    │
    ▼
Final Report Generator
```

---

# Module 1: Target Understanding Agent

## Objective

Normalize user input and identify:

- Target
- Mechanism
- Modality
- Development Stage
- Disease Area

## Input Examples

```text
TMEM175 activator

NLRP3 inhibitor

KRAS degrader

EGFR antibody
```

## Output Example

```json
{
  "target": "TMEM175",
  "mechanism": "Activator",
  "modality": "Small Molecule",
  "indication": "Parkinson Disease",
  "stage": "Hit Identification"
}
```

## Additional Tasks

### Synonym Expansion

```text
TMEM175

Transmembrane Protein 175

Lysosomal Potassium Channel

PARK19
```

### Related Biology Expansion

```text
Lysosome

Autophagy

α-Synuclein

Parkinson Disease
```

---

# Module 2: Literature Mining Agent

## Objective

Retrieve literature and supporting resources related to the target.

## Priority Sections

Focus specifically on:

```text
Methods

Experimental Procedures

Materials and Methods

Supporting Information

Supplementary Methods

Code Availability

Data Availability

Author Notes
```

instead of only abstract or results.

---

## Data Sources

### Publications

```text
PubMed

PMC

Nature

Cell

Science

ACS

Elsevier

Wiley

Springer
```

### Preprints

```text
bioRxiv

medRxiv

arXiv
```

### Patents

```text
Google Patent

WIPO

USPTO

CNIPA
```

### Code Repositories

```text
GitHub

GitLab

Bitbucket
```

### Public Data Repositories

```text
Zenodo

Figshare

Dryad

HuggingFace

ModelScope

Kaggle
```

---

# Module 3: Method Extraction Agent

## Objective

Extract structured experimental knowledge from articles.

---

## Extracted Data Fields

```json
{
  "method": "",
  "purpose": "",
  "conditions": "",
  "readout": "",
  "stage": "",
  "target": "",
  "reference": ""
}
```

---

## Example

### Input Article

```text
SPR was performed using Biacore T200.
Protein concentration 100 nM.
HEPES buffer.
Temperature 25 °C.
```

### Structured Output

```json
{
  "method": "SPR",
  "category": "Biophysics",
  "purpose": "Binding Validation",
  "protein_concentration": "100 nM",
  "buffer": "HEPES",
  "temperature": "25C",
  "readout": "KD"
}
```

---

# Module 4: Wet Lab Extraction Agent

## Objective

Classify assays into a standardized ontology.

---

# Protein Level

## Biophysical Assays

```text
SPR

MST

ITC

DSF

BLI

NMR
```

---

## Structural Biology

```text
Cryo-EM

X-ray Crystallography

NMR Structure

HDX-MS
```

---

## Biochemical Assays

```text
Kinase Assay

Enzyme Assay

ATP Competition

Binding Assay

Functional Assay
```

---

# Cellular Level

## Functional Assays

```text
Reporter Gene Assay

Cell Viability

Cell Proliferation

Apoptosis

Migration

Differentiation
```

---

## Cellular Mechanism Assays

```text
Western Blot

ELISA

Flow Cytometry

Immunofluorescence

High Content Imaging

Single Cell Sequencing
```

---

## Omics

```text
RNA-seq

Proteomics

Metabolomics

Spatial Transcriptomics
```

---

# Animal Level

## PK

```text
IV PK

PO PK

Bioavailability

Distribution
```

---

## PD

```text
Target Engagement

Biomarker

Pathway Modulation
```

---

## Efficacy

```text
Tumor Inhibition

Behavior Assay

Disease Model
```

---

## Safety

```text
Toxicology

Histopathology

Safety Pharmacology
```

---

# Module 5: Dry Lab Extraction Agent

## Objective

Extract computational tools and workflows from literature.

---

## Extract Tool Information

```json
{
  "tool_name": "",
  "github": "",
  "license": "",
  "language": "",
  "hardware": "",
  "application": "",
  "publication": ""
}
```

---

## Example

### DiffDock

```json
{
  "tool_name": "DiffDock",
  "github": true,
  "license": "MIT",
  "language": "Python",
  "gpu_required": true,
  "application": "Protein-Ligand Docking"
}
```

---

# Dry Lab Classification

## Structure Prediction

```text
AlphaFold

OpenFold

Chai-1

SeedFold

Protenix
```

---

## Protein Design

```text
RFdiffusion

ProteinMPNN

ESM

Boltz
```

---

## Docking

```text
Vina

Smina

GNINA

DiffDock
```

---

## Molecular Dynamics

```text
GROMACS

AMBER

OpenMM

NAMD
```

---

## Free Energy

```text
FEP+

Perses

OpenFE
```

---

## Generative Chemistry

```text
REINVENT

MolGPT

GraphGA

Pocket2Mol
```

---

# Module 6: Knowledge Graph Builder

## Objective

Convert isolated methods into a connected experimental workflow.

---

## Example Graph

```text
Virtual Screening
        │
        ▼
Hit Identification
        │
        ▼
Binding Validation
(SPR/MST)
        │
        ▼
Functional Assay
        │
        ▼
MOA Validation
(Mutagenesis)
        │
        ▼
Structure Determination
(CryoEM)
        │
        ▼
Lead Optimization
        │
        ▼
PK/PD
        │
        ▼
PCC
```

---

# Experiment Ontology

```text
Target

 ├── Protein

 │      ├── Biophysics

 │      ├── Biochemistry

 │      └── Structure

 ├── Cell

 │      ├── Functional

 │      ├── Mechanistic

 │      └── Omics

 ├── Animal

 │      ├── PK

 │      ├── PD

 │      ├── Efficacy

 │      └── Safety

 └── Clinical Biomarker
```

---

# Module 7: Experiment Recommendation Engine

## Objective

Recommend experiments according to development stage.

---

# Stage 1: Hit Identification

## Recommended Wet Lab

```text
HTS

Fragment Screening

DEL

Virtual Screening Validation
```

## Recommended Dry Lab

```text
Docking

DiffDock

GNINA

AF3

Pocket Detection
```

---

# Stage 2: Hit Validation

## Protein

```text
SPR

MST

ITC
```

## Cell

```text
Functional Assay

Target Engagement
```

---

# Stage 3: MOA Validation

```text
Mutagenesis

CryoEM

HDX-MS

Long MD Simulation
```

---

# Stage 4: Lead Optimization

```text
Selectivity

ADME

Microsome Stability

CYP

hERG

PK
```

---

# Stage 5: PCC

```text
Rodent PK

PD Biomarker

Toxicology

Safety Assessment

Candidate Selection
```

---

# Module 8: Development Planner Agent

## Objective

Generate a complete target-specific development plan.

---

## Example Output

### TMEM175 Activator

---

### Hit Discovery

#### Recommended Tools

```text
GNINA

DiffDock

Pocket2Mol
```

#### Reason

```text
Identify novel activator scaffolds.
```

---

### Hit Validation

#### Recommended Assays

```text
SPR

MST

Patch Clamp
```

#### Purpose

```text
Validate direct binding and channel activation.
```

---

### Mechanism Study

#### Recommended Assays

```text
Site-directed Mutagenesis

CryoEM

Long-Time MD
```

#### Purpose

```text
Understand allosteric activation mechanism.
```

---

### Lead Optimization

#### Recommended Studies

```text
ADME

PK

Selectivity

Off-target Assessment
```

---

### PCC

#### Recommended Studies

```text
Rodent PK

PD Biomarker

Safety Pharmacology

GLP Toxicology
```

---

# Data Model

## Core Experimental Card

```json
{
  "target": "TMEM175",
  "method": "SPR",
  "category": "Biophysics",
  "stage": "Hit Validation",
  "purpose": "Binding Validation",
  "sample_type": "Protein",
  "conditions": {
    "temperature": "25C",
    "buffer": "HEPES"
  },
  "readout": "KD",
  "references": [
    "PMID:XXXX"
  ]
}
```

---

# Final Skill Output Format

## Section 1

Experimental Landscape

```text
What assays have been reported for this target?
```

---

## Section 2

Recommended Experiments

```text
What experiments should be performed next?
```

---

## Section 3

Computational Tools

```text
Which open-source tools are available?

Are they deployable locally?

What hardware is required?

What problem do they solve?
```

---

## Section 4

Development Roadmap

```text
Hit ID
↓
Hit Validation
↓
MOA
↓
Lead Optimization
↓
PCC
```

---

## Section 5

Gap Analysis

```text
What experiments have not been reported?

What computational approaches are missing?

What represents the highest-value next step?
```

---

# Long-Term Evolution

## V1

Literature-based Method Extraction

---

## V2

Target-Centric Experimental Knowledge Graph

---

## V3

Automated SOP Generator

---

## V4

AI Scientist for Drug Discovery Development Planning

```text
Input:
Target + Stage

Output:
Literature-backed Experimental Playbook
+
Computational Workflow Recommendation
+
Development Strategy
+
Risk Assessment
+
Next-Step Prioritization
```
