"""Lot 13: standalone local test pilot, no existing instance may be named."""
from pathlib import Path
import argparse,hashlib,json,os,re,shutil,subprocess,sys,time,uuid,zipfile
from codec import need,sha,encode,put,read,safe,build_roundtrip,MEMBERS,readback

HERE=Path(__file__).resolve().parent
TOOLS=HERE/'retained-tools'
PINS=read(HERE/'owner_pins.json')
def clean_env():
    allowed={'PATH','PATHEXT','SYSTEMROOT','WINDIR','SYSTEMDRIVE','COMSPEC','USERPROFILE','HOME','HOMEDRIVE','HOMEPATH','LOCALAPPDATA','APPDATA','TEMP','TMP','PROGRAMFILES','PROGRAMFILES(X86)','PROGRAMW6432','PROCESSOR_ARCHITECTURE','NUMBER_OF_PROCESSORS','LANG','LC_ALL'}
    return {k:v for k,v in os.environ.items() if k.upper() in allowed}

def probe_diag_python(executable,env):
    # Resolve the actual interpreter without relying on wrapper identity. Require
    # the retained Diag CLI and its real jsonschema dependency, not a mock.
    probe=("import sys,json, jsonschema,kristaldiag.cli; "
           "print(json.dumps({'python':sys.executable,'cli':kristaldiag.cli.__file__}))")
    r=subprocess.run([*executable,'-B','-c',probe],cwd=HERE,env=env,capture_output=True,timeout=30)
    if r.returncode:return None
    try:
        data=json.loads(r.stdout)
        exe=Path(data['python'])
        cli=Path(data['cli']).resolve()
        expected=(TOOLS/'Kristal/KristalDiag/kristaldiag/cli.py').resolve()
        if not exe.is_absolute() or not exe.is_file() or cli!=expected:return None
    except (ValueError,KeyError,TypeError,OSError):return None
    doctor=subprocess.run([str(exe),'-B','-m','kristaldiag','doctor','--target',str(HERE)],cwd=HERE,env=env,capture_output=True,timeout=45)
    if doctor.returncode or b'jsonschema: OK' not in doctor.stdout or b'vendored-contract-integrity: OK' not in doctor.stdout:return None
    return str(exe)

def select_diag_python(env,explicit=None):
    explicit=explicit or os.environ.get('KRISTAL_DIAG_PYTHON')
    candidates=[('explicit',[str(explicit)])] if explicit else [('capsule_python',[sys.executable])]
    if not explicit and os.name=='nt' and shutil.which('py'):
        candidates.append(('global_py3',['py','-3']))
    for label,cmd in candidates:
        try:exe=probe_diag_python(cmd,env)
        except (OSError,subprocess.TimeoutExpired):exe=None
        if exe:return exe
        print('KristalDiag interpreter refused:',label,flush=True)
    raise ValueError('diag_python_unavailable')

def node_env(diag_python=None):
    env=clean_env()
    env.update(PYTHONUTF8='1',PYTHONIOENCODING='utf-8',PYTHONDONTWRITEBYTECODE='1')
    p=subprocess.run(['node','-p','process.execPath'],cwd=HERE,env=env,capture_output=True,timeout=30)
    need(p.returncode==0,'node_probe');node=Path(p.stdout.decode().strip())
    need(node.is_absolute() and node.is_file(),'node_direct_path')
    p=subprocess.run([str(node),'-p','process.execPath'],cwd=HERE,env=env,capture_output=True,timeout=30)
    need(p.returncode==0 and Path(p.stdout.decode().strip()).resolve()==node.resolve(),'node_direct_executable')
    env['KRISTAL_NODE_DIRECT']=str(node)
    env['PYTHONPATH']=os.pathsep.join(str(TOOLS/'Kristal'/n) for n in ('KristalDiag','Kristal-Manager'))
    for n in ('KristalDiag','Kristal-Manager'):
        p=str(TOOLS/'Kristal'/n)
        if p not in sys.path:sys.path.insert(0,p)
    env['KRISTAL_DIAG_PYTHON']=select_diag_python(env,diag_python)
    return env

def owner_check(owner):
    bad=[]
    for rel,h in PINS.items():
        try:
            b=safe(owner,rel).read_bytes()
            if sha(b)!=h:bad.append(rel)
        except (OSError,ValueError):bad.append(rel)
    if bad:
        print('Références Capsule Manager divergentes:')
        for rel in bad:print(rel)
        raise ValueError('owner_source_diverged')
    return len(PINS)

def stage_owner(owner,stage):
    owner_check(owner)
    for rel,h in PINS.items():
        data=safe(owner,rel).read_bytes()
        need(sha(data)==h,'owner_changed_while_staging')
        put(stage/rel,data)
    return len(PINS)

def pack_file(root,rel):
    need(isinstance(rel,str) and re.fullmatch(r'[A-Za-z0-9._/-]+',rel) and all(x not in ('','.','..') for x in rel.split('/')),'pack_path')
    q=root
    for part in rel.split('/'):
        q=q/part;st=q.lstat();need(not q.is_symlink() and not getattr(st,'st_file_attributes',0)&0x400,'pack_link')
    need(q.is_file() and q.resolve().is_relative_to(root.resolve()) and q.stat().st_size<=64*1024*1024,'pack_file')
    return q

def verify_pack():
    pins=read(HERE/'pack_pins.json')
    need(all(sha(pack_file(HERE,rel).read_bytes())==h for rel,h in pins.items()),'pack_hash')
    actual={p.relative_to(HERE).as_posix() for p in HERE.rglob('*') if p.is_file() and '__pycache__' not in p.parts and p.name!='pack_pins.json'}
    need(actual==set(pins),'pack_inventory')
    return len(pins)

def worker(phase,root,stage,token,expected,out,env):
    e=dict(env);e['KX_ROOT']=str(root.resolve());e['KX_MANAGER_ENV_FILE']=str(root/'no-operator-env')
    p=subprocess.run([sys.executable,'-B',str(HERE/'native_worker.py'),phase,str(root),str(stage),token,str(expected),str(out)],env=e,cwd=root,capture_output=True,timeout=900)
    if p.returncode:
        try:
            x=json.loads(p.stderr.decode().strip().splitlines()[-1])
            kind=x.get('error_type');reason=x.get('reason')
            if isinstance(kind,str) and re.fullmatch('[A-Za-z0-9_]{1,80}',kind) and isinstance(reason,str) and re.fullmatch('[a-z0-9_]{1,100}',reason):
                print('Diagnostic natif:',kind,reason)
                raise RuntimeError('native_'+phase+'_'+reason)
        except (ValueError,IndexError,UnicodeError):pass
        raise ValueError('native_'+phase+'_failed')
    return read(out)

def adopt(owner):
    base=owner/'tools'
    need(base.is_dir() and not base.is_symlink() and not getattr(base.lstat(),'st_file_attributes',0)&0x400,'owner_tools_parent')
    dest=base/'kristal-operations'
    need(not dest.exists(),'adoption_destination_exists')
    tmp=base/('.kristal-pending-'+uuid.uuid4().hex)
    try:
        tmp.mkdir()
        for rel,h in read(HERE/'pack_pins.json').items():
            b=pack_file(HERE,rel).read_bytes();need(sha(b)==h,'adopt_hash')
            put(tmp/rel,b)
        put(tmp/'pack_pins.json',(HERE/'pack_pins.json').read_bytes())
        owner_check(owner)
        need(not dest.exists(),'adoption_race')
        tmp.rename(dest)
        need(all(sha(pack_file(dest,p).read_bytes())==h for p,h in read(HERE/'pack_pins.json').items()),'installed_integrity')
    finally:
        if tmp.exists():shutil.rmtree(tmp)
    return str(dest)

def run(args):
    checks={};start=time.monotonic();stage_name='initial';run_dir=None;status='BLOCKED_OR_INCOMPLETE';failure_details={}
    def check(name,fn):
        nonlocal stage_name
        stage_name=name;print(name,flush=True)
        evidence=fn()
        checks[name]={'verdict':'PASS','evidence':evidence}
        return evidence
    try:
        check('pack_integrity',verify_pack)
        owner=args.owner_root.resolve()
        check('owner_pins_before',lambda:owner_check(owner))
        env=check('node_and_diag_runtime',lambda:node_env(args.diag_python))
        checks['node_and_diag_runtime']['evidence']={'node_direct':True,'diag_doctor':True,'utf8':True,'separate_diag_python':Path(env['KRISTAL_DIAG_PYTHON'])!=Path(sys.executable)}
        def deps():
            import zstandard,dotenv
            return True
        check('python_dependencies',deps)
        root=args.data_root.resolve()
        need(not root.is_relative_to(owner) and not owner.is_relative_to(root),'private_data_root')
        root.mkdir(parents=True,exist_ok=True)
        need(not root.is_symlink() and not getattr(root.lstat(),'st_file_attributes',0)&0x400,'data_root_link')
        token=uuid.uuid4().hex[:16]
        run_dir=root/('konnaxion-pilot-'+token);run_dir.mkdir(mode=0o700)
        stage=run_dir/'owner-stage'
        check('pinned_owner_stage',lambda:stage_owner(owner,stage))
        def local_tests():
            te=dict(env);te['LOT13_TEST_OWNER']=str(stage);te['LOT13_TEST_ROOT']=str(run_dir)
            result=subprocess.run([sys.executable,'-B',str(HERE/'test_lot13.py')],cwd=run_dir,env=te,capture_output=True,timeout=300)
            if result.returncode!=0 or b'Ran 5 tests' not in result.stderr or b'OK' not in result.stderr:
                output=(result.stdout+b'\n'+result.stderr).decode('utf-8','replace').replace('\r\n','\n')
                failed=re.findall(r'^(test_[a-z0-9_]+) \(.*?\) \.\.\. (?:ERROR|FAIL)$',output,re.M)
                diagnostics=[]
                for line in output.splitlines():
                    if line.startswith('K13-DIAG '):
                        try:diagnostics.append(json.loads(line[len('K13-DIAG '):]))
                        except ValueError:pass
                failure_details.update({'returncode':result.returncode,'failed_tests':failed,'diag':diagnostics[:5]})
                print('Local test diagnosis:',json.dumps(failure_details,ensure_ascii=True),flush=True)
                # The vector contains only synthetic data. Print the exception trace
                # locally; the ZIP contains only bounded structured diagnostics.
                print(output[-12000:],flush=True)
                raise ValueError('local_tests_failed')
            return 5
        check('local_harness_and_owner_vectors',local_tests)
        src=run_dir/'source';dst=run_dir/'restore';src.mkdir();dst.mkdir()
        expected=run_dir/'capture.json'
        capture=check('owner_native_backup_set',lambda:worker('capture',src,stage,token,expected,expected,env))
        source='k13-'+token+'-src'
        backup=capture['backup_id'];need(re.fullmatch(r'[a-z0-9_-]+',backup),'backup_id')
        folder=src/'backups'/source/'manual'/backup
        blobs={n:safe(folder,n).read_bytes() for n in MEMBERS}
        check('exact_owner_backup_members',lambda:len(blobs) if {n:sha(v) for n,v in blobs.items()}==capture['hashes'] else (_ for _ in ()).throw(ValueError('capture_drift')))
        binding={'checkpoint_id':uuid.uuid4().hex,'instance_id':source,'backup_id':backup,'backup_class':'manual','manifest_sha256':sha(blobs['backup-manifest.json']),'snapshot_sha256':sha(encode(capture['snapshot'])),'fixture_only':True}
        versions={'capsule_manager':'reviewed-owner-files','owner_pin_sha256':sha(encode(PINS)),'postgres':capture['postgres_version']}
        def conserve():
            rebuilt,_,_,facts=build_roundtrip(run_dir/'construction',TOOLS,binding,blobs,versions,env)
            target=dst/'backups'/source/'manual'/backup
            for rel,b in rebuilt.items():put(target/rel,b)
            shutil.rmtree(run_dir/'construction')
            return facts
        facts=check('authenticated_kristal_and_diagnostic',conserve)
        check('fresh_process_archive_readback',lambda:sha(readback(run_dir,env))==facts['archive_sha256'] or (_ for _ in ()).throw(ValueError('readback_hash')))
        restored=check('owner_restore_plan_and_native_target',lambda:worker('restore',dst,stage,token,expected,run_dir/'restore-result.json',env))
        check('canonical_source_backup_unchanged',lambda:all(sha(safe(folder,n).read_bytes())==capture['hashes'][n] for n in MEMBERS) or (_ for _ in ()).throw(ValueError('canonical_backup_changed')))
        # Keep canonical source plus protected publication and actual restored media. Remove only
        # temporary reconstructed plaintext backup copy in the fresh isolated target.
        shutil.rmtree(dst/'backups')
        shutil.rmtree(stage)
        check('owner_pins_after',lambda:owner_check(owner))
        status='KONNAXION_LOCAL_PILOT_PASS_PRODUCTION_BLOCKED'
        print(status,flush=True)
        if not args.no_adopt and (owner/'tools/kristal-operations').exists():
            print('Pilote deja present: aucune reinstallation ni ecrasement.')
        elif not args.no_adopt:
            stage_name='adoption'
            print('Nouveau repertoire uniquement:',owner/'tools/kristal-operations')
            if input('Adopter le pilote local qualifie (O/N)? ').strip().upper()=='O':
                check('new_pilot_directory',lambda:adopt(owner))
                status='KONNAXION_LOCAL_PILOT_ADOPTED_PRODUCTION_BLOCKED'
    except Exception as exc:
        # No arbitrary exception content in report, except fixed stage codes.
        msg=str(exc);code=msg if re.fullmatch('[a-z0-9_]{1,100}',msg) else type(exc).__name__
        checks[stage_name]={'verdict':'FAIL','reason':code,'exception_type':type(exc).__name__}
        if failure_details:checks[stage_name]['diagnostics']=failure_details
        if getattr(exc,'diagnostics',None):checks[stage_name]['diagnostics']=exc.diagnostics
        status='BLOCKED_OR_INCOMPLETE'
    if 'owner_pins_before' in checks and checks['owner_pins_before']['verdict']=='PASS' and 'owner_pins_after' not in checks:
        try:checks['owner_pins_after']={'verdict':'PASS','evidence':owner_check(args.owner_root.resolve())}
        except Exception:checks['owner_pins_after']={'verdict':'FAIL','reason':'owner_source_diverged'};status='BLOCKED_OR_INCOMPLETE'
    report={'lot':'13','revision':'R2','status':status,'checks':checks,'duration_seconds':round(time.monotonic()-start,3),'target_activation':False,'real_capsule':False,'production_qualified':False,'scope':'synthetic KCM owner Backup Set with native PostgreSQL and media'}
    dl=Path.home()/'Downloads';dl.mkdir(exist_ok=True)
    path=dl/('Kristal_Operations_Lot13_Result_'+uuid.uuid4().hex[:12]+'.zip')
    with zipfile.ZipFile(path,'x',compression=zipfile.ZIP_DEFLATED) as z:z.writestr('report.json',encode(report))
    print(status);print(path)
    if run_dir:print('Dossier prive du pilote:',run_dir)
    return 0 if status.startswith('KONNAXION_LOCAL_PILOT_') else 1

if __name__=='__main__':
    p=argparse.ArgumentParser()
    p.add_argument('--owner-root',type=Path,default=Path(r'C:\mycode\Konnaxion\Konnaxion_Capsule_Manager'))
    p.add_argument('--data-root',type=Path,required=True)
    p.add_argument('--diag-python',type=Path,help='Existing Python executable with jsonschema (optional; otherwise use owner or py -3)')
    p.add_argument('--no-adopt',action='store_true')
    sys.exit(run(p.parse_args()))
