# EVM Bytecode and Source code Crawler

## Statistics (as of Apr 25, 2025)

- evm-0. Filter by the latest timestamp: 76,458,898
  - In `bigquery-public-data.crypto_ethereum.contracts`, for a given address A,
    there can be many columns having different timestamps. We select the latest
    timestamp among them.
- evm-1. Filter by deployed timestamp: 68,650,069
  - From the evm-0 data, we select contracts deployed before 2025.
- evm-2. Filter by bytecode: 63,848,134
  - From the evm-1 data, we select contracts having meaningful bytecodes; there
    are some contracts not having any bytecodes (I guess they are
    self-destructed).
- evm-3. Filter by transaction: 8,977,917
  - From the evm-2 data, we select contracts having at least one incoming
    transactions. Contracts without any incoming transactions may be created
    for testing purpose.
- evm-4. Same as evm-3: 8,977,917
- evm-5. Deduplicate by bytecode: 977,295
  - We deduplicate evm-4 by their bytecodes

In summary, we have collected 977K EVM bytecodes in total. From 68.6M contracts
deployed before 2025, we got 8.9M meaningful contracts. We then dedeuplicated
them by their bytecodes.

Among 977K EVM bytecodes, we have collected 613,627 source codes from Etherscan.
