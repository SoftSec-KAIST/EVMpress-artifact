# EVMpress - GroundTruth

## Statistics (as of Apr 25, 2025)

- Total source code: 613,627
  - Vyper source code: 1,999
  - Solidity source code with old compiler versions: 1,477
  - JSON decoding errors: 13

- Total compiled source code: 610,138
  - Proxy contracts: 17,835
  - Mismatched contracts: 1,916
  - Incomplete compilation info: 29

- Total bytecode-matched contracts: 590,358
- Contracts deduplicated by source code: 524,846
  - Comments and spaces are removed
- Contracts deduplicated by bytecode: 378,146
  - Normalized bytecode used when matching bytecode

In summary, from 613K contracts with source code, we got 378K unique contracts
of which on-chain bytecode is matched with our compiled bytecode.
