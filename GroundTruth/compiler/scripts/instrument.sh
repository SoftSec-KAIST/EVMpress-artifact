#!/bin/bash

set -e

VERSIONS=(
  "4 11 26"
  "5 0 17"
  "6 0 12"
  "7 0 6"
)
#VERSIONS=(
#  "5 0 0"
#)

COMPILER_DIR="/solc-src"
SOLC_URL="https://github.com/ethereum/solidity.git"

for version in "${VERSIONS[@]}"; do
  IFS=' ' read -r -a array <<< "$version"
  minor="${array[0]}"
  patch_start="${array[1]}"
  patch_end="${array[2]}"
  for i in $(seq $patch_start $patch_end); do
    version="v0.$minor.$i"
    python3 /scripts/instrument.py "${COMPILER_DIR}/solc-${version}" "${version}"
    echo -n > "${COMPILER_DIR}/solc-${version}/prerelease.txt"
  done
done

echo "Instrumentation complete"
