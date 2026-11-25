{
  pkgs,
  source,
  installed,
  dependencyLibrary,
  specification,
  versions,
}:
let
  config = pkgs.writeText "renv-foreign-dll-owner.json" (
    builtins.toJSON {
      specification = specification // {
        dlls = specification.dlls // {
          jsonlite = "hello";
        };
      };
      inherit versions;
    }
  );
in
pkgs.runCommand "renv-native-dll-owner-control" { } ''
  if ${pkgs.python3}/bin/python3 ${../pkgs/build-renv-project/native-library.py} \
      ${pkgs.R} ${source} ${installed} ${dependencyLibrary} ${config} "$TMPDIR/rejected" > log 2>&1; then
    echo "Accepted a DLL attributed to another namespace" >&2
    exit 1
  fi
  grep -F 'File outside original R owner:' log | grep -F 'jsonlite.so'
  mkdir "$out"
  cp log "$out/"
''
