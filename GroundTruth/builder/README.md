# EVM Bytecode GT builder

## Statistics (as of Apr 25, 2025)

- Contracts deduplicated by bytecode: 378,146
- Contracts with function GT: 370,745
  - JUMPDEST mismatch issue: 6,130
  - Lack of AST (solc-v0.4.11): 936
  - Recursive type printing: 5
  - Invalid codegen data: 5
  - GT not generated for some reason: 325
- Contracts with storage GT: 377,602
  - Lack of AST (solc-v0.4.11): 483
  - Recursive type printing: 1
  - Invalid codegen data: 4
  - GT not generated for some reason: 56
- Contracts with both function and storage GT: 370,745

In summary, from 378K unique contracts, we have successfully built both
function and storage GT for 370K contracts.
