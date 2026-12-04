"""Create a checksummed handoff bundle, excluding only the local environment."""
import hashlib
import json
import zipfile
from .experiments import ROOT


def main():
    assert json.loads((ROOT/'results'/'audit.json').read_text())['status']=='passed'
    files=sorted(p for p in ROOT.rglob('*') if p.is_file() and
                 not any(part in ('.venv','__pycache__') for part in p.relative_to(ROOT).parts)
                 and p.name!='manifest_sha256.json')
    manifest={p.relative_to(ROOT).as_posix():hashlib.sha256(p.read_bytes()).hexdigest() for p in files}
    path=ROOT/'manifest_sha256.json'
    path.write_text(json.dumps(manifest,indent=2)+'\n',encoding='utf-8')
    output=ROOT.parent/'MATH332_Food_Delivery_Research.zip'
    with zipfile.ZipFile(output,'w',compression=zipfile.ZIP_DEFLATED,compresslevel=6) as archive:
        for file in files+[path]:
            archive.write(file,arcname=(ROOT.name+'/'+file.relative_to(ROOT).as_posix()))
    with zipfile.ZipFile(output) as archive:
        assert archive.testzip() is None
    print(f'{output}\n{len(files)+1} files; {output.stat().st_size/1e6:.1f} MB; ZIP integrity passed')


if __name__=='__main__':
    main()
