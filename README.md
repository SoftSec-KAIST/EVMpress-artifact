# EVMpress-artifact

An artifact repository for EVM decompilation research.

+ EVMpress: Precise Type Inference for Next-Generation EVM Decompilation:
  [(link)]()

## Datasets

We open-source our dataset to facilitate research in EVM decompilation
[(link)](https://drive.google.com/file/d/1GxopOB5UJemXwp7oOpAJ1e0E1lVPeODW/view?usp=sharing).
This includes:

- Compiled bytecode for each contract.
- Metadata about each contract, including its bytecode and compilation details
- Ground truth mappings between source code and bytecode, including function and
  type information.

We do not include the collected source codes due to licensing restrictions and
they are available via the collection step.

## Requirements

+ Ubuntu 22.04+
+ Dotnet 9+
+ Python 3.8+

## How to reproduce

First, you can clone the repository using

```
git clone https://github.com/SoftSec-KAIST/EVMpress-artifact.git --recurse-submodules
```

### 1. Source Code Collection

> 💡 You can skip this step if you already have collected the source codes.

To build the dataset, you need to collect the contract source codes.
We provide a script to automate this process, which downloads the codes from
[Etherscan](etherscan.io). See [this directory](./GroundTruth/crawler/).

### 2. Ground Truth Generation

> 💡 You can skip this step if you already have downloaded the dataset.

Using the downloaded codes, you can compile the source codes and generate the
ground truth mappings.

#### 2-1. Compilation

We provide a script to compile the Solidity compilers, which will modify the
compilers to output the necessary information for ground truth generation
[(link)](./GroundTruth/compiler/scripts/).
You can use [this docker file](./GroundTruth/compiler/Dockerfile) to collect and
compile the compiler source codes.

After compiling the compilers, you can use the provided scripts to compile the
collected contract codes to generate the bytecode and the necessary information
for ground truth generation. See [this file](./GroundTruth/compiler/compile.py).

#### 2-2. Ground Truth Extraction

After compiling the codes, you can use the provided scripts to generate the
ground truth mappings. See [this directory](./GroundTruth/builder/).

### 3. Model Evaluation

We provide evaluation scripts for the generated ground truth mappings.
We compare EVMpress against other state-of-the-art decompilation tools such as
[Gigahorse](https://github.com/nevillegrech/gigahorse-toolchain.git) and
[VarLifter](https://github.com/wsong-nj/VarLifter.git).

For reproducibility, we use the commit `18ce2685` for Gigahorse, and the commit
`47f9e681` for VarLifter. Especially, VarLifter has no support for executing
multiple instances at once, so we provide its modified version that allows for
parallel execution.

#### 3-1. EVMpress

To run EVMpress, you can find [this file](./Evaluation/Ours/run.py).

To evaluate its result, you can find [this file](./Evaluation/Ours/eval.py).

#### 3-2. Gigahorse

To run Gigahorse, you can use the following instruction:

```
python3 ./Implementation/Gigahorse/gigahorse.py --disable-inline -w {{output_dir}} {{hex_dir}}
```

To evaluate Gigahorse, you can find [this file](./Evaluation/Gigahorse/eval.py).

#### 3-3. VarLifter

To run VarLifter, you can find [this file](./Implementation/VarLifter/run.py).

To evaluate VarLifter, you can find [this file](./Evaluation/VarLifter/eval.py).