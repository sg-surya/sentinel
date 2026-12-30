"""Install the bundled skill to an explicit project; never overwrite."""
import argparse
from pathlib import Path
import shutil

HOSTS={'claude':'.claude','codex':'.agents','antigravity':'.agents'}
SOURCE=Path(__file__).resolve().parents[1]/'sentinel'

def install(project,host):
    project=Path(project).resolve(strict=True)
    if not project.is_dir(): raise ValueError('Project must be a directory')
    folder=project
    for component in (HOSTS[host],'skills'):
        folder=folder/component
        if folder.is_symlink(): raise ValueError('Refusing symlink installation directory')
        folder.mkdir(exist_ok=True)
    destination=folder/'sentinel'
    if destination.exists() or destination.is_symlink():
        raise FileExistsError('SENTINEL already exists; inspect and upgrade manually')
    if any(p.is_symlink() for p in SOURCE.rglob('*')): raise ValueError('Unexpected source symlink')
    shutil.copytree(SOURCE,destination,ignore=shutil.ignore_patterns('__pycache__','*.pyc'))
    return destination

if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--project',required=True);parser.add_argument('--host',choices=HOSTS,required=True)
    args=parser.parse_args()
    try: print(install(args.project,args.host))
    except (OSError,ValueError) as exc: parser.error(str(exc))
