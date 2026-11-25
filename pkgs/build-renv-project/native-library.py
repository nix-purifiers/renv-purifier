"""Project an authored C ABI using the original SDK and renv-installed packages."""
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys

sdk, source, installed, dependency, configuration, output = map(Path, sys.argv[1:])
data = json.loads(configuration.read_text())
spec = data['specification']


def owned(path, root):
    path = path.resolve(strict=True)
    if not path.is_relative_to(root.resolve()):
        raise ValueError(f'File outside original R owner: {path}')
    return path


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


r = owned(sdk / 'bin/R', sdk)
r_home = owned(Path(subprocess.check_output([r, 'RHOME'], text=True).strip()), sdk)
r_lib = owned(r_home / 'lib/libR.so', sdk)
r_headers = owned(r_home / 'include', sdk)
roots = [installed / 'library', dependency / 'library']
search = ':'.join(map(str, roots))
home = Path('home').absolute()
home.mkdir()
env = dict(os.environ, HOME=str(home), R_LIBS_SITE=search, R_LIBS_USER='', R_LIBS='')
ns_code = ', '.join(json.dumps(name) for name in spec['namespaces'])
dll_code = ', '.join(json.dumps(name) for name in spec['dlls'])
program = f'''
for (name in c({ns_code})) {{
  ns <- loadNamespace(name)
  cat("namespace", name, as.character(getNamespaceVersion(ns)),
      getNamespaceInfo(ns, "path"), sep="\\t")
  cat("\\n")
}}
for (name in c({dll_code})) {{
  dll <- getLoadedDLLs()[[name]]
  if (is.null(dll)) stop("Missing requested R DLL ", name)
  cat("dll", name, dll[["path"]], sep="\\t")
  cat("\\n")
}}
'''
receipt = subprocess.check_output([sdk / 'bin/Rscript', '--vanilla', '-e', program],
                                  text=True, env=env)
namespaces = {}
dlls = {}
for line in receipt.splitlines():
    kind, name, *fields = line.split('\t')
    if kind == 'namespace':
        version, path = fields
        expected = next((root / name for root in roots if (root / name).is_dir()), None)
        if expected is None or Path(path).resolve() != expected.resolve() or version != data['versions'][name]:
            raise ValueError(f'R namespace differs from locked owner/version: {name}')
        namespaces[name] = owned(expected, expected.parent)
    elif kind == 'dll':
        dlls[name] = Path(fields[0])
if set(namespaces) != set(spec['namespaces']) or set(dlls) != set(spec['dlls']):
    raise ValueError('Incomplete original R namespace or DLL receipt')
for name, path in dlls.items():
    dlls[name] = owned(path, namespaces[spec['dlls'][name]])

bridge, header = (owned(source / spec[key], source) for key in ('bridge', 'header'))
probe = Path('bridge-checked.c')
probe.write_text(f'#include {json.dumps(str(bridge))}\n#include {json.dumps(str(header))}\n')
with probe.open('a') as declarations:
    for name in spec['exports']:
        declarations.write(f'\nstatic __typeof__(&{name}) check_{name} = &{name};\n')
(output / 'lib').mkdir(parents=True)
(output / 'include').mkdir()
library = output / 'lib/libapplication.so'
exports = Path('exports.map')
exports.write_text('{ global: ' + ' '.join(name + ';' for name in spec['exports']) + ' local: *; };\n')
subprocess.run([
    'cc', '-shared', '-fPIC', '-Wl,-z,defs', f'-Wl,--version-script,{exports}',
    '-I', r_headers, '-DSDK_HOME=' + json.dumps(str(r_home)),
    '-DRENV_PROJECT_LIBRARIES=' + json.dumps(search),
    '-o', library, probe, f'-Wl,-rpath,{r_lib.parent}', r_lib, '-lpthread', '-ldl',
], check=True)
symbols = subprocess.check_output(['nm', '-D', '--defined-only', library], text=True)
defined = {parts[-1]: parts[-2] for line in symbols.splitlines()
           if len(parts := line.split()) >= 3}
if set(defined) != set(spec['exports']) or any(kind not in ('T', 'W') for kind in defined.values()):
    raise ValueError('Dynamic ABI symbols differ from declared function exports')
shutil.copyfile(header, output / 'include' / header.name)
inputs = [r, r_lib, bridge, header, *dlls.values(),
          *(owned(r_headers / name, sdk) for name in
            ('Rembedded.h', 'Rinterface.h', 'Rinternals.h', 'R_ext/Parse.h')),
          *(path / 'DESCRIPTION' for path in namespaces.values())]
(output / 'native-library.json').write_text(json.dumps({
    'rHome': str(r_home),
    'namespaces': {name: str(path) for name, path in namespaces.items()},
    'dlls': {name: str(path) for name, path in dlls.items()},
    'inputs': {str(path): digest(path) for path in inputs},
    'librarySHA256': digest(library),
    'exports': spec['exports'],
}, sort_keys=True) + '\n')
