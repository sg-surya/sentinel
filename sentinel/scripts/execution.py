"""Opt-in npm script runner for reviewed, disposable projects.

No network isolation or filesystem sandbox is supplied. Never run against real data,
credentials or untrusted code. Child output is discarded rather than ingested.
"""
import json
import os
import shutil
import subprocess
import time
import signal

SCRIPT_NAMES=('lint','typecheck','type-check','check:types','test','build')

def plan(manifests,lockfiles):
    root=next((m for m in manifests if m.get('path')=='package.json'),None)
    if not root:return []
    npm=root.get('package_manager','unknown') in {'unknown','npm'} and not any(x in lockfiles for x in ('pnpm-lock.yaml','yarn.lock','bun.lock','bun.lockb'))
    return [{'id':name,'command':'npm run '+name if npm else name,'supported':npm,
             'status':'NOT_EXECUTED','reason':'Requires reviewed synthetic local workspace and permission' if npm else 'Non-npm package manager; agent must use reviewed host-native command'}
            for name in SCRIPT_NAMES if name in root.get('scripts',[])]

def run_script(root,folder,run_id,script,timeout):
    if script not in SCRIPT_NAMES:raise ValueError('Unsupported verification script')
    package=root/'package.json'
    if package.is_symlink() or not package.is_file():raise ValueError('Root package manifest unavailable')
    data=json.loads(package.read_text(encoding='utf-8'))
    manager=data.get('packageManager','')
    if isinstance(manager,str) and manager and not manager.startswith('npm@'):raise ValueError('Only root npm projects supported')
    scripts=data.get('scripts',{})
    if script not in scripts or not isinstance(scripts[script],str):raise ValueError('Script is not declared')
    # npm lifecycle hooks are arbitrary project code; require independent review as part of permission.
    if any((root/x).exists() for x in ('pnpm-lock.yaml','yarn.lock','bun.lock','bun.lockb')):raise ValueError('Only root npm projects supported')
    npm=shutil.which('npm')
    if not npm:raise ValueError('npm not installed')
    # Reduce inherited secrets. This is not isolation; scripts can still read local files.
    allowed={'PATH','PATHEXT','SYSTEMROOT','WINDIR','COMSPEC','SYSTEMDRIVE','TEMP','TMP','TMPDIR','LANG','LC_ALL'}
    env={k:v for k,v in os.environ.items() if k.upper() in allowed}
    home=folder/'verification-home'
    if home.is_symlink():raise ValueError('Refusing symlink verification directory')
    home.mkdir(exist_ok=True)
    env.update(HOME=str(home),USERPROFILE=str(home),APPDATA=str(home),LOCALAPPDATA=str(home),
               NPM_CONFIG_USERCONFIG=str(home/'npmrc'),NPM_CONFIG_CACHE=str(home/'cache'),
               NPM_CONFIG_OFFLINE='true',NPM_CONFIG_AUDIT='false',NPM_CONFIG_FUND='false',CI='true')
    start=time.monotonic()
    kwargs={'start_new_session':True} if os.name!='nt' else {'creationflags':subprocess.CREATE_NEW_PROCESS_GROUP}
    p=subprocess.Popen([npm,'run',script],cwd=root,env=env,stdin=subprocess.DEVNULL,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL,**kwargs)
    try:
        code=p.wait(timeout=timeout)
        result={'status':'PASS' if code==0 else 'FAIL','exit_code':code}
    except subprocess.TimeoutExpired:
        # Best-effort termination of the spawned tree. Not a sandbox; detached children can escape.
        if os.name!='nt':
            try:os.killpg(p.pid,signal.SIGKILL)
            except ProcessLookupError:pass
        else:
            taskkill=shutil.which('taskkill')
            if taskkill:
                try:subprocess.run([taskkill,'/PID',str(p.pid),'/T','/F'],stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL,timeout=10)
                except (OSError,subprocess.TimeoutExpired):pass
            if p.poll() is None:p.kill()
        p.wait(timeout=10)
        result={'status':'TIMEOUT','exit_code':None}
    return {'run_id':run_id,'script':script,'command':'npm run '+script,'duration_ms':round((time.monotonic()-start)*1000),**result,
            'scope':'Authorized disposable local workspace; script exit only, not test coverage or functional proof.'}
