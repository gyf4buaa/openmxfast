"""Recover three examples from the pinned GPU source archive. No private inputs needed."""
import hashlib
import io
import json
import re
import sys
import tarfile
from pathlib import Path

from sources import src

HERE = Path(__file__).resolve().parent
EXAMPLES = json.loads((HERE / 'examples.json').read_text(encoding='utf-8'))


def verify(buf, expected, name):
    if hashlib.sha256(buf).hexdigest() != expected:
        raise ValueError(f'Different contents for {name}')
    return buf


def single_point(name, raw):
    doc = raw.decode('utf-8').replace('\r\n', '\n')
    options = {'level.of.stdout': '2', 'level.of.fileout': '1',
               'System.Name': 'calc', 'DATA.PATH': './data', 'scf.restart': 'off'}
    if name == 'H2O':
        options['MD.Type'] = 'Nomd'
    for key, value in options.items():
        pattern = r'(?mi)^[ \t]*' + re.escape(key) + r'[ \t]+[^\n]*'
        setting = key + ' ' + value
        if re.search(pattern, doc):
            doc = re.sub(pattern, setting, doc)
        else:
            doc = doc.rstrip() + '\n' + setting + '\n'
    doc = re.sub(r'(?mi)^\s*scf\.eigen\.lib[ \t]+[^\n]*', '', doc)
    return (doc.rstrip() + '\n').encode('utf-8')


def prepare(archive):
    with archive.open('rb') as f:
        digest = hashlib.sha256()
        for block in iter(lambda: f.read(1 << 20), b''):
            digest.update(block)
    if digest.hexdigest() != src['gpu'][1]:
        raise ValueError('Unexpected GPU archive. Run python3 sources.py cuda')
    wanted = {}
    files = {}
    for name, item in EXAMPLES.items():
        folder = 'large_example' if name == 'GEL' else 'input_example'
        wanted[f'work/{folder}/{name}.dat'] = (name, item['source_sha256'])
        for path, sha in item['data'].items():
            wanted['DFT_DATA19/' + path] = ('data/' + path, sha)
    with tarfile.open(archive, 'r|gz') as source:
        for entry in source:
            rel = entry.name.partition('/')[2]
            if not entry.isfile() or rel not in wanted:
                continue
            key, sha = wanted.pop(rel)
            buf = verify(source.extractfile(entry).read(), sha, rel)
            if key in EXAMPLES:
                buf = verify(single_point(key, buf), EXAMPLES[key]['official'], key)
                key += '.official'
            files[key] = buf
    if wanted:
        raise ValueError(f'Missing resources {sorted(wanted)}')
    with tarfile.open('cases.tgz', 'x:gz') as dest:
        for path, data in sorted(files.items()):
            item = tarfile.TarInfo('cases/' + path)
            item.size = len(data)
            dest.addfile(item, io.BytesIO(data))
    print('Verified', len(files), 'files and wrote cases.tgz')


if __name__ == '__main__':
    prepare(Path(sys.argv[1] if len(sys.argv) > 1 else 'gpu.tgz'))
