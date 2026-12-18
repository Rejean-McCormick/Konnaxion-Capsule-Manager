import json
import pytest
from kristal_manager.verified_local_archive import archive_verified, inventory
from kristal_manager.core import ManagerError


def workspace(tmp_path):
    src=tmp_path/'sample-v9'; src.mkdir(); (src/'kristal.workspace.json').write_text('{"title":"Sample"}')
    (src/'empty').mkdir(); (src/'data.bin').write_bytes(bytes(range(256)))
    return src


def test_verified_roundtrip(tmp_path):
    src=workspace(tmp_path); expected=inventory(src); dest=tmp_path/'backup.zip'
    result=archive_verified(src,dest)
    assert inventory(src)==expected==result['entries']
    assert result['source_removed'] is False
    assert result['manager_restore_name']=='sample'
    assert json.loads((tmp_path/'backup.zip.verification.json').read_text())==result
    with pytest.raises(ManagerError): archive_verified(src,dest)


def test_refuse_destination_in_source(tmp_path):
    src=workspace(tmp_path)
    with pytest.raises(ManagerError): archive_verified(src,src/'backup.zip')


def test_refuse_symlink(tmp_path):
    src=workspace(tmp_path)
    try: (src/'linked').symlink_to(src/'data.bin')
    except OSError: pytest.skip('symlinks unavailable')
    with pytest.raises(ManagerError): archive_verified(src,tmp_path/'backup.zip')
