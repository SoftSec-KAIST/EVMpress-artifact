#!/bin/bash

set -e

VERSIONS=(
  "4 11 26"
  "5 0 17"
  "6 0 12"
  "7 0 6"
)

SOLC_URL="https://github.com/ethereum/solidity.git"
COMPILER_DIR="/solc-src"

mkdir -p "$COMPILER_DIR"

for version in "${VERSIONS[@]}"; do
  IFS=' ' read -r -a array <<< "$version"
  minor="${array[0]}"
  patch_start="${array[1]}"
  patch_end="${array[2]}"
  for i in $(seq $patch_start $patch_end); do
    version="v0.$minor.$i"
    git clone $SOLC_URL --branch "$version" "${COMPILER_DIR}/solc-${version}"
    pushd $COMPILER_DIR/solc-$version/
    cd $COMPILER_DIR/solc-$version/
    git submodule update --init --recursive
    popd
  done
done

echo "Cloning complete"
