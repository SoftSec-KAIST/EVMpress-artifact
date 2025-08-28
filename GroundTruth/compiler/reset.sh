VERSIONS=(
  "4 11 26"
  "5 0 17"
  "6 0 12"
  "7 0 6"
)

COMPILER_DIR="/data1/jidoc01/solc-src"

for version in "${VERSIONS[@]}"; do
  IFS=' ' read -r -a array <<< "$version"
  minor="${array[0]}"
  patch_start="${array[1]}"
  patch_end="${array[2]}"
  for i in $(seq $patch_start $patch_end); do
    version="v0.$minor.$i"
    pushd $COMPILER_DIR/solc-$version
    git reset --hard HEAD
    popd
  done
done

echo "Resetting complete"