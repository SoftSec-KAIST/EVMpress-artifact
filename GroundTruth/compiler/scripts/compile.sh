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

export CC=/usr/bin/gcc-10
export CXX=/usr/bin/g++-10

COMPILER_DIR="/solc-src"
BOOST_DIR="/boost_1_65_1/"

for version in "${VERSIONS[@]}"; do
  IFS=' ' read -r -a array <<< "$version"
  minor="${array[0]}"
  patch_start="${array[1]}"
  patch_end="${array[2]}"
  for i in $(seq $patch_start $patch_end); do
    version="v0.$minor.$i"
    pushd $COMPILER_DIR/solc-$version/
    git submodule update --init --recursive # for under v0.5.0
    mkdir -p build
    cd build
    cmake .. -DTEST=0 -DBoost_NO_BOOST_CMAKE=TRUE -DBoost_NO_SYSTEM_PATHS=TRUE -DBOOST_INCLUDEDIR=$BOOST_DIR/boost/ -DBOOST_ROOT=$BOOST_DIR
    make -j85
    popd
  done
done

echo "Compilation complete"
