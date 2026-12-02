"""Apply only two pinned public asset corrections to the verified Revision 07 render input."""
from pathlib import Path
import json,hashlib
root=Path('qa-input')
manifest=json.loads((root/'manifest.json').read_text())
expected=manifest['candidate'].copy()
patches={"script.js":"3541f7a068bcd601928dc09fd1babcfd11d824df478ece2114a6e010fa43cb91","styles.css":"957a62ab5ea7f1f0d84a3d7f8eea7ee2bbc33821b8272d3d089b4f3e5a6144ea"}
for name,digest in patches.items():
    data=(Path('.github/qa/corrected-public')/name).read_bytes()
    assert hashlib.sha256(data).hexdigest()==digest, name
    (root/'candidate/public'/name).write_bytes(data)
    expected[name]=digest
actual={p.relative_to(root/'candidate/public').as_posix():hashlib.sha256(p.read_bytes()).hexdigest() for p in (root/'candidate/public').rglob('*') if p.is_file()}
assert actual==expected, 'Corrected public asset tree mismatch'
Path('corrected-render-manifest.json').write_text(json.dumps({'source_archive_sha256':manifest['source_archive_sha256'],'changes':patches,'files':expected},indent=2))
print('Exact corrected public render tree verified:',len(actual),'files; only pinned script.js and styles.css changed')
