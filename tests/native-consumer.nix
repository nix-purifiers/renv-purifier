{ pkgs, projections }:
let
  python = pkgs.python3.withPackages (p: [ p.cffi ]);
  catalog = "${projections.native}/catalog.json";
in
assert projections.native == projections.python-ffi;
assert projections.native == projections.java-ffi;
pkgs.runCommandCC "renv-native-consumers" { } ''
  export HOME="$TMPDIR/home"
  mkdir "$HOME"
  library=$(${pkgs.jq}/bin/jq -er '.libraries.application' ${catalog})
  include=$(${pkgs.jq}/bin/jq -er '.includeDirectories[0]' ${catalog})
  cc -I"$include" ${./native-consumer.c} "$library" -Wl,-rpath,"$(dirname "$library")" -o native-consumer
  ./native-consumer
  ${python}/bin/python3 ${./native-consumer.py} "$library" ctypes
  ${python}/bin/python3 ${./native-consumer.py} "$library" cffi
  ${pkgs.jdk21}/bin/java --enable-preview --enable-native-access=ALL-UNNAMED --source 21 \
    ${./NativeR.java} "$library"
  mkdir "$out"
  cp ${catalog} "$out/catalog.json"
''
