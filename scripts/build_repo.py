#!/usr/bin/env python3
"""Build a static flat APT repository. Does not execute package contents."""
import argparse
import bz2
import gzip
import hashlib
import lzma
import re
import shutil
import subprocess
from email.utils import formatdate
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
ARCHITECTURES = 'iphoneos-arm iphoneos-arm64 iphoneos-arm64e'


def build(output):
    output = output.resolve()
    if output == ROOT or output in ROOT.parents or any(output == ROOT / x for x in ('debs','assets','scripts','.github')):
        raise ValueError('Choose a separate output directory, e.g. _site')
    if output.exists():
        shutil.rmtree(output)
    output.mkdir(parents=True)
    (output / 'debs').mkdir()
    shutil.copy2(ROOT / 'index.html', output)
    shutil.copy2(ROOT / 'CydiaIcon.png', output)
    shutil.copytree(ROOT / 'assets', output / 'assets')
    (output / '.nojekyll').touch()
    count = 0
    for package in sorted((ROOT / 'debs').glob('*.deb')):
        if not package.is_file():
            continue
        name = package.name
        if not re.fullmatch(r'[A-Za-z0-9._+~-]+\.deb', name):
            stem = re.sub(r'[^A-Za-z0-9._+~-]', '_', package.stem)[:100]
            name = stem + '-' + hashlib.sha256(name.encode()).hexdigest()[:12] + '.deb'
        target = output / 'debs' / name
        if target.exists():
            raise ValueError('Duplicate package filename: ' + name)
        shutil.copy2(package, target)
        count += 1
    index = subprocess.check_output(['dpkg-scanpackages','--multiversion','debs','/dev/null'], cwd=output)
    files = {'Packages': index, 'Packages.gz': gzip.compress(index, compresslevel=9, mtime=0),
             'Packages.bz2': bz2.compress(index, compresslevel=9), 'Packages.xz': lzma.compress(index, preset=6)}
    for name, data in files.items():
        (output / name).write_bytes(data)
    release = ['Origin: BorisBumaga Repo','Label: BorisBumaga Repo','Suite: stable','Version: 2.0','Codename: ios',
               'Architectures: ' + ARCHITECTURES,'Components: main','Description: Tweaks and tools for jailbroken iOS',
               'Date: ' + formatdate(usegmt=True)]
    for field, algo in [('MD5Sum','md5'),('SHA1','sha1'),('SHA256','sha256'),('SHA512','sha512')]:
        release.append(field + ':')
        for name, data in files.items():
            release.append(' %s %d %s' % (hashlib.new(algo,data).hexdigest(),len(data),name))
    (output / 'Release').write_text('\n'.join(release)+'\n', encoding='utf-8')
    print('Built %d package(s) into %s' % (count, output))

if __name__ == '__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output', type=Path, default=ROOT/'_site')
    build(parser.parse_args().output)
