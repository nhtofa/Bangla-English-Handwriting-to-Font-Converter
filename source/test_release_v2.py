from pathlib import Path
from zipfile import ZipFile
import pytest

def test_verify_archive_rejects_unlisted_photo_and_traversal(tmp_path):
    from release_v2 import verify_archive
    for name in ('Notebook-photo.png','../secret'):
        zpath=tmp_path/(name.rsplit('/',1)[-1]+'.zip')
        with ZipFile(zpath,'x') as z:z.writestr(name,b'must not be distributed')
        with pytest.raises(ValueError,match='unexpected archive members'):
            verify_archive(zpath)
