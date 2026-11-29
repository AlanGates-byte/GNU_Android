#!/usr/bin/env python3
"""Download Arch Linux ARM packages, without installing anything."""
import argparse, hashlib, os, re, shutil, subprocess, sys, tarfile
from collections import defaultdict
from pathlib import Path
from urllib.parse import quote, urlsplit

DEFAULT = 'https://cdnmirror.com/archlinuxarm'
DEFAULT_SKIP = Path('/data/adb/modules/gnu_android/installed.txt')

def curl(url, target):
    subprocess.run(['curl','-fL','--retry','3','--connect-timeout','15',
                    '--proto','=https','--proto-redir','=https','-o',str(target),url], check=True)

def parse(raw):
    d = defaultdict(list)
    key = None
    for line in raw.decode('utf-8', 'replace').splitlines():
        if re.fullmatch(r'%[A-Z0-9_]+%',line): key = line[1:-1]
        elif not line: key = None
        elif key: d[key].append(line)
    return d

def splitdep(s):
    m = re.fullmatch(r'([^<>=\s]+)(?:(>=|<=|=|>|<)([^\s]+))?',s)
    if not m: raise ValueError('Unsupported dependency: '+s)
    return m.groups()

def read_installed(path):
    """Read plain names, pacman -Q output, or .PKGINFO-style records."""
    names = set()
    for raw in path.read_text(encoding='utf-8-sig').splitlines():
        line = raw.split('#', 1)[0].strip()
        if not line:
            continue
        if '=' in line:
            key, value = (x.strip() for x in line.split('=', 1))
            if key != 'pkgname':
                continue
            line = value
        name = line.split()[0] if line else ''
        # Also accept package archive filenames, including epochs.
        m = re.fullmatch(r'(.+)-[^-]+-[^-]+-(?:aarch64|any)\.pkg\.tar\.(?:xz|zst|gz)', name)
        if m:
            name = m.group(1)
        if re.fullmatch(r'[A-Za-z0-9@._+\-]+', name):
            names.add(name)
    return names


def hashfile(path):
    h=hashlib.sha256()
    with path.open('rb') as f:
        for b in iter(lambda:f.read(1024*1024),b''): h.update(b)
    return h.hexdigest()

def valid(path, digest):
    return path.is_file() and not path.is_symlink() and hashfile(path)==digest

def main():
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument('packages',nargs='+',help='package names (e.g. git python)')
    ap.add_argument('-o','--output',type=Path,default=Path('/data/local/tmp'),
                    help='download directory (default: /data/local/tmp)')
    ap.add_argument('--mirror',default=DEFAULT,help='HTTPS mirror base (before /aarch64)')
    ap.add_argument('--repos',nargs='+',default=['core','extra','alarm','aur'])
    skip_args=ap.add_mutually_exclusive_group()
    skip_args.add_argument('--skip',type=Path,help=f'installed package list (default: {DEFAULT_SKIP})')
    skip_args.add_argument('--no-skip',action='store_true',help='ignore the installed package list')
    ap.add_argument('--no-deps',action='store_true')
    ap.add_argument('--fetch-optional',action='store_true',
                    help='also fetch optional dependencies of explicitly requested packages and their required dependencies')
    ap.add_argument('--plan',action='store_true',help='show plan only (still downloads repository metadata)')
    ap.add_argument('--refresh',action='store_true',help='refresh cached repository databases')
    ap.add_argument('--provider',action='append',default=[],metavar='VIRTUAL=PACKAGE')
    ap.add_argument('--strict-versions',action='store_true',help='require vercmp for nontrivial version constraints')
    a=ap.parse_args()
    if a.no_deps and a.fetch_optional:
        ap.error('--no-deps and --fetch-optional cannot be combined')
    if urlsplit(a.mirror).scheme!='https': ap.error('HTTPS mirror required')
    if not all(re.fullmatch(r'[a-zA-Z0-9_-]+',r) for r in a.repos): ap.error('invalid repo')
    out=a.output.expanduser().resolve(); out.mkdir(parents=True,exist_ok=True)
    dbdir=out/'.db'/hashlib.sha256(a.mirror.rstrip('/').encode()).hexdigest()[:16]; dbdir.mkdir(parents=True,exist_ok=True)
    skip=set()
    if a.no_skip:
        print(':: Installed list disabled (--no-skip)',flush=True)
    else:
        if a.skip is not None:
            paths=[a.skip]
        else:
            # Prefer the canonical module list, then common alternative locations.
            paths=[DEFAULT_SKIP, DEFAULT_SKIP.with_name('packages.txt'),
                   Path('/data/local/tmp/installed.txt'), Path.cwd()/'installed.txt']
        loaded=[]
        for skip_path in dict.fromkeys(paths):
            try:
                names=read_installed(skip_path)
            except FileNotFoundError:
                if a.skip is not None: raise
                continue
            skip.update(names)
            loaded.append(skip_path)
            print(f':: Loaded {len(names)} installed package names from {skip_path}',flush=True)
            if a.skip is not None or names:
                break
        if not loaded:
            print(f'WARNING: no installed list found (expected {paths[0]}); no packages skipped',file=sys.stderr,flush=True)
        elif not skip:
            print('WARNING: installed list contains no recognized package names',file=sys.stderr,flush=True)
    choices = {"libcrypt.so": "libxcrypt"}
    choices.update(s.split("=", 1) for s in a.provider)
    records={}; provides=defaultdict(list)
    mirror=a.mirror.rstrip('/')+'/aarch64'
    for repo in a.repos:
        db=dbdir/(repo+'.db'); temp=db.with_suffix('.part')
        if a.refresh or not db.exists():
            print(':: Sync',repo,flush=True)
            curl(f'{mirror}/{repo}/{repo}.db',temp)
            # Validate archive before replacing cached database.
            with tarfile.open(temp,'r:*') as tf:
                if not any(m.isfile() and m.name.endswith('/desc') for m in tf):
                    raise ValueError('No package records in '+repo)
            temp.replace(db)
        # Support both combined desc records and split desc/depends records.
        # Gather all fields before indexing packages, regardless of tar order.
        entries={}
        with tarfile.open(db,'r:*') as tf:
            for m in tf:
                if not m.isfile(): continue
                parent,sep,kind=m.name.rpartition('/')
                if not sep or kind not in ('desc','depends'): continue
                entry=entries.setdefault(parent,defaultdict(list))
                for key,values in parse(tf.extractfile(m).read()).items():
                    for value in values:
                        if value not in entry[key]: entry[key].append(value)
        count=0; dependency_count=0
        for d in entries.values():
            if not all(d.get(k) for k in ('NAME','VERSION','FILENAME','SHA256SUM','ARCH')): continue
            name=d['NAME'][0]
            if d['ARCH'][0] not in ('aarch64','any') or name in records: continue
            records[name]=(repo,d)
            count+=1
            dependency_count+=bool(d.get('DEPENDS') or d.get('OPTDEPENDS'))
            for p in d.get('PROVIDES',[]):
                pn,op,pv=splitdep(p); provides[pn].append((name,pv if op=='=' else None))
        print(f':: {repo}: {count} packages indexed, {dependency_count} with dependency metadata',flush=True)
        if count and not dependency_count:
            print(f'WARNING: no dependency metadata found in {repo}',file=sys.stderr)
    vercmp=shutil.which('vercmp'); unchecked=set()
    def satisfies(actual,op,expected,dep):
        if not op: return True
        if actual is None: return False
        # SONAME dependencies require an exact ABI match, even without vercmp.
        if op == '=' and splitdep(dep)[0].endswith('.so'):
            return actual == expected
        if actual==expected: n=0
        elif vercmp:
            n=int(subprocess.check_output([vercmp,actual,expected],text=True).strip())
        else:
            if a.strict_versions: raise ValueError('vercmp required for '+dep)
            unchecked.add((dep,actual)); return True
        return {'=':n==0,'>':n>0,'<':n<0,'>=':n>=0,'<=':n<=0}[op]
    def resolve(dep):
        name,op,v=splitdep(dep)
        if name in records and satisfies(records[name][1]['VERSION'][0],op,v,dep): return name
        candidates=sorted({p for p,pv in provides.get(name,[]) if satisfies(pv,op,v,dep)})
        if name in choices:
            if choices[name] in candidates: return choices[name]
            raise ValueError('Invalid provider for '+dep+': '+choices[name])
        selected=[p for p in candidates if p in visited or p in skip]
        if len(selected)==1: return selected[0]
        if len(candidates)==1: return candidates[0]
        if candidates: raise ValueError('Multiple providers for '+dep+': '+', '.join(candidates)+'; use --provider '+name+'=PACKAGE')
        raise ValueError('Unresolved dependency: '+dep)
    visited=set(); order=[]
    def visit(dep):
        name=resolve(dep)
        if name in visited: return
        visited.add(name)
        if not a.no_deps:
            for child in records[name][1].get('DEPENDS',[]): visit(child)
        order.append(name)
    roots=[]
    for dep in a.packages:
        visit(dep)
        name=resolve(dep)
        if name not in roots: roots.append(name)
        if not a.no_deps and not any(records[name][1].get(k) for k in ('DEPENDS','OPTDEPENDS')):
            print(f'WARNING: {name} has no dependency metadata in the repository record; verify if unexpected.',file=sys.stderr)
    if a.fetch_optional:
        for name in roots:
            for entry in records[name][1].get('OPTDEPENDS',[]):
                # Descriptions follow ': '; do not split version epochs (e.g. >=1:2.0).
                dep=entry.split(': ',1)[0].strip()
                try:
                    optional=resolve(dep)
                except ValueError as e:
                    print(f'WARNING: optional dependency of {name} skipped: {e}',file=sys.stderr)
                    continue
                if optional not in visited:
                    print(f':: Optional {name}: {optional}',flush=True)
                    visit(dep)
    plan=[]
    for name in order:
        repo,d=records[name]; fn=d['FILENAME'][0]; digest=d['SHA256SUM'][0]
        if Path(fn).name!=fn or fn in ('.','..') or not re.fullmatch(r'[0-9a-fA-F]{64}',digest): raise ValueError('Invalid package metadata: '+name)
        plan.append((name,repo,fn,digest.lower(),d['VERSION'][0]))
        print(('SKIP ' if name in skip else 'GET  ')+name+' '+d['VERSION'][0])
    for dep,actual in sorted(unchecked): print(f'WARNING: version not checked: {dep} (candidate {actual})',file=sys.stderr)
    skipped=sum(n in skip for n,*_ in plan)
    print(f':: {len(plan)} packages, {skipped} skipped (installed), {len(plan)-skipped} to fetch/check',flush=True)
    if skip and not skipped:
        print('WARNING: none of the installed package names matched this dependency plan',file=sys.stderr,flush=True)
    if a.plan: return
    for name,repo,fn,digest,version in plan:
        if name in skip: continue
        dest=out/fn
        if valid(dest,digest): print(':: Cached',fn,flush=True); continue
        tmp=out/(fn+'.part')
        print(':: Download',fn,flush=True)
        curl(f'{mirror}/{repo}/{quote(fn,safe="")}',tmp)
        if not valid(tmp,digest):
            tmp.unlink(missing_ok=True); raise ValueError('SHA256 mismatch: '+fn)
        tmp.replace(dest)
    manifest=out/'packages.tsv'
    old={}
    if manifest.exists():
        for line in manifest.read_text().splitlines()[1:]:
            fields=line.split('\t')
            if len(fields)==5: old[fields[2]]=fields
    for name,repo,fn,digest,version in plan:
        if name not in skip: old[fn]=[name,version,fn,repo,digest]
    temp=out/'packages.tsv.part'
    temp.write_text('name\tversion\tfilename\trepo\tsha256\n'+''.join('\t'.join(v)+'\n' for v in old.values()))
    temp.replace(manifest)
    print(':: Done. Files in',out)
    print(':: SHA256 checked against mirror metadata; OpenPGP signatures NOT verified.')

if __name__=='__main__':
    try: main()
    except (ValueError,OSError,tarfile.TarError,subprocess.CalledProcessError) as e:
        print('ERROR:',e,file=sys.stderr); sys.exit(1)
