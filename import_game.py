"""Import one GameCube disc from a completed local archive, without changing the archive."""
import hashlib
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
from core import RUNTIME, GC_FORMATS, library, disc_info

def extractor():
    installed = shutil.which('7z')
    if installed:
        return installed
    for folder in ('7-Zip','NVIDIA Corporation/NVIDIA App'):
        exe = Path(os.environ['ProgramFiles'])/folder/'7z.exe'
        if exe.is_file():
            return str(exe)
    raise RuntimeError('7-Zip is required for archive import')

def import_game(archive):
    if archive.suffix.lower() not in ('.7z','.zip'):
        raise ValueError('Select a completed ZIP or 7z archive')
    exe = extractor()
    listing = subprocess.check_output([exe,'l','-slt','-sccUTF-8','--',str(archive)],encoding='utf-8')
    members = [line[7:] for line in listing.splitlines() if line.startswith('Path = ') and
               Path(line[7:]).suffix.lower() in GC_FORMATS]
    if len(members)!=1:
        raise ValueError('Archive must contain one GameCube disc')
    member = members[0]
    if any(x in member for x in '*?'):
        raise ValueError('Invalid disc name')
    destination = RUNTIME/'games'
    destination.mkdir(exist_ok=True)
    output = destination/(hashlib.sha256(str(archive.resolve()).encode()).hexdigest()[:16]+Path(member).suffix.lower())
    if output.exists():
        return output
    with tempfile.TemporaryDirectory(dir=destination) as folder:
        temp = Path(folder)/'disc.tmp'
        with temp.open('wb') as target:
            subprocess.run([exe,'x','-so','-spd','-y','--',str(archive),member],
                           stdout=target,check=True)
        with temp.open('rb') as f:
            header = f.read(256)
        if not disc_info(header,output):
            raise ValueError('Disc header is not GameCube')
        temp.rename(output)
    return output

if __name__=='__main__':
    path = import_game(Path(sys.argv[1]))
    print('Registered',[(key,title) for key,(file,title) in library().items() if file==path])
