"""Create and verify a local workspace ZIP using existing Manager export/import.

Never moves or deletes the original, or publishes. File bytes and directory
paths only; no guarantee of filesystem metadata or external dependencies.
"""
from __future__ import annotations
import argparse
import hashlib
import json
import os
import stat
from pathlib import Path
from tempfile import TemporaryDirectory
from .workspace_tools import export_workspace
from .core import import_local, ManagerError

def digest(path):
    with path.open('rb') as f:
        h = hashlib.sha256()
        for chunk in iter(lambda: f.read(1024*1024), b''):
            h.update(chunk)
        return h.hexdigest()

def reject_link(path):
    s = path.lstat()
    if path.is_symlink() or getattr(s, 'st_file_attributes', 0) & getattr(stat, 'FILE_ATTRIBUTE_REPARSE_POINT', 0x400):
        raise ManagerError(f'Link/reparse point refused: {path}')
    if not (stat.S_ISREG(s.st_mode) or stat.S_ISDIR(s.st_mode)):
        raise ManagerError(f'Special filesystem entry refused: {path}')

def inventory(root):
    reject_link(root)
    result = {}
    for directory, dirs, files in os.walk(root, followlinks=False, onerror=lambda e: (_ for _ in ()).throw(e)):
        for name in dirs+files:
            path = Path(directory)/name
            reject_link(path)
            result[path.relative_to(root).as_posix()] = {'type':'directory'} if path.is_dir() else {'type':'file','sha256':digest(path)}
    return result

def archive_verified(source, destination):
    raw = Path(source).expanduser().absolute()
    for p in [raw,*raw.parents]: reject_link(p)
    source = raw.resolve(strict=True)
    dest = Path(destination).expanduser().absolute()
    for p in [dest.parent,*dest.parent.parents]: reject_link(p)
    dest = dest.parent.resolve(strict=True)/dest.name
    report_path = dest.with_name(dest.name+'.verification.json')
    if dest.exists() or report_path.exists() or dest.is_relative_to(source):
        raise ManagerError('Use a new archive and report outside the source workspace')
    before = inventory(source)
    export_workspace(source, dest)
    archive_hash = digest(dest)
    with TemporaryDirectory(prefix='kristal-verify-',dir=dest.parent) as tmp:
        restored = import_local(dest, Path(tmp))
        if len(restored)!=1 or inventory(restored[0]) != before or inventory(source) != before or digest(dest)!=archive_hash:
            raise ManagerError('Archive verification failed; source retained; do not rely on ZIP')
        restored_name = restored[0].name
    result = {'status':'VERIFIED_FILE_CONTENTS_AND_RELATIVE_PATHS', 'source':str(source),
              'original_name':source.name,'manager_restore_name':restored_name,
              'archive':str(dest),'archive_sha256':archive_hash,'entries':before,
              'source_removed':False,'qualification':'NOT_ESTABLISHED',
              'limitations':'No ACL, timestamps, hardlinks, external references or filesystem metadata guarantee. Restore to a new directory and compare with entries before moving the original.'}
    with report_path.open('x',encoding='utf-8') as f:
        json.dump(result,f,ensure_ascii=False,indent=2); f.write('\n')
    return result

def main(argv=None):
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('source',type=Path); p.add_argument('archive',type=Path)
    args=p.parse_args(argv)
    try:
        result=archive_verified(args.source,args.archive)
    except (OSError, ValueError, RuntimeError, ManagerError) as exc:
        p.exit(1,f'Archive not verified: {exc}\n')
    print(json.dumps({k:v for k,v in result.items() if k!='entries'},ensure_ascii=False,indent=2))
    return 0
if __name__=='__main__': raise SystemExit(main())
