{
  lib,
  runCommandCC,
  python3,
  R,
  writeText,
}:
{
  source,
  installed,
  dependencyLibrary,
  specification,
  versions,
}:
let
  relative =
    value:
    builtins.isString value
    && value != ""
    && builtins.all (part: part != "" && part != "." && part != "..") (lib.splitString "/" value);
  identifier =
    value: builtins.isString value && builtins.match "[A-Za-z_][A-Za-z0-9_]*" value != null;
  config = writeText "renv-native-specification.json" (
    builtins.toJSON {
      inherit specification versions;
    }
  );
in
assert lib.assertMsg (
  builtins.attrNames specification == [
    "bridge"
    "dlls"
    "exports"
    "header"
    "initialize"
    "namespaces"
  ]
  && relative specification.bridge
  && relative specification.header
  && builtins.all identifier specification.exports
  && builtins.elem specification.initialize specification.exports
  && lib.unique specification.exports == specification.exports
  && specification.namespaces != [ ]
  && builtins.all (name: builtins.hasAttr name versions) specification.namespaces
  && builtins.all identifier (builtins.attrNames specification.dlls)
  && builtins.all (name: builtins.elem name specification.namespaces) (
    builtins.attrValues specification.dlls
  )
) "Invalid renv nativeBridge specification";
runCommandCC "renv-native-bridge"
  {
    nativeBuildInputs = [ python3 ];
    passthru.nativeContext = {
      inherit
        source
        installed
        dependencyLibrary
        specification
        versions
        ;
    };
  }
  ''
    python3 ${./native-library.py} ${R} ${source} ${installed} ${dependencyLibrary} ${config} "$out"
  ''
