"""Only disposable, isolated synthetic Konnaxion fixtures; never accepts real instance IDs."""
from pathlib import Path
import hashlib,json,os,re,secrets,subprocess,sys,tarfile
from codec import need,sha,encode,read,put,MEMBERS,safe
import zstandard as zstd

def tar_inventory(path,root):
    inventory={};seen=set();total=0
    with path.open('rb') as raw,zstd.ZstdDecompressor().stream_reader(raw) as reader,tarfile.open(fileobj=reader,mode='r|') as tar:
        for m in tar:
            n=m.name.rstrip('/') if m.isdir() else m.name
            need(re.fullmatch(r'[a-z0-9._/-]+',n) and all(x not in ('','.','..') for x in n.split('/')),'tar_unsafe_name')
            need(n not in seen and (m.isdir() or m.isfile()) and not m.issparse(),'tar_unsafe_type_or_duplicate')
            seen.add(n);need(len(seen)<=64,'tar_entries')
            if root:
                need(n==root or n.startswith(root+'/'),'tar_root')
                need(n!=root or m.isdir(),'tar_root_type')
            if m.isfile():
                need(0<=m.size<=1024*1024,'tar_file_limit');total+=m.size;need(total<=4*1024*1024,'tar_total_limit')
                f=tar.extractfile(m);data=f.read(m.size+1);need(len(data)==m.size,'tar_size')
                inventory[n]=data
    return inventory

def validated_set(folder,source,backup):
    need(set(p.name for p in folder.iterdir())==set(MEMBERS),'backup_exact_members')
    blobs={n:safe(folder,n).read_bytes() for n in MEMBERS}
    doc=json.loads(blobs['backup-manifest.json'])
    need(doc['instance_id']==source and doc['backup_id']==backup and doc['backup_class']=='manual' and doc['status']=='verified','backup_binding')
    need(doc['security']['secrets_included'] is False and doc['security']['full_disk_backup'] is False,'manifest_security')
    need(doc['checksums']=={n:sha(b) for n,b in blobs.items() if n!='backup-manifest.json'},'owner_manifest_hashes')
    need(blobs['postgres.dump'].startswith(b'PGDMP'),'native_dump')
    media=tar_inventory(folder/'media.tar.zst','media')
    logs=tar_inventory(folder/'logs.tar.zst','logs')
    env=tar_inventory(folder/'env.tar.zst',None)
    need(set(env)=={'env-metadata.json'},'env_inventory')
    envdoc=json.loads(env['env-metadata.json'])
    need(envdoc=={'schema_version':'kx-redacted-env-v1','secrets_included':False,'files':[{'file':'fixture.env','keys':['FIXTURE_SECRET']}]},'env_redaction')
    need(set(media)=={'media/a.bin','media/nested/b.bin'} and set(logs)=={'logs/fixture.txt'},'fixture_files')
    return blobs,{n.removeprefix('media/'):sha(v) for n,v in media.items()}

def docker(*args):
    r=subprocess.run(['docker',*args],capture_output=True,timeout=60)
    need(r.returncode==0,'docker_command_failed');return r.stdout.decode('utf-8').strip()

def local_context():
    context=docker('context','show')
    data=json.loads(docker('context','inspect',context))
    host=data[0]['Endpoints']['docker']['Host']
    need(host.startswith(('npipe://','unix://')),'nonlocal_docker_context')
    need(docker('info','--format','{{.OSType}}')=='linux','docker_linux_required')
    return json.loads(docker('image','inspect','postgres:16'))[0]['Id']

def resources(project):
    label='label=com.docker.compose.project='+project
    return {kind:docker(*args,'--filter',label).splitlines() for kind,args in [('containers',['ps','-aq']),('volumes',['volume','ls','-q']),('networks',['network','ls','-q'])]}

def check_resources(project,image,*,running):
    r=resources(project);need(not r['networks'] and set(r['volumes'])<= {project+'_db'} and len(r['containers'])<=1,'fixture_resource_scope')
    if running:need(len(r['containers'])==1 and r['volumes']==[project+'_db'],'fixture_resources')
    for cid in r['containers']:
        x=json.loads(docker('inspect',cid))[0]
        need(x['Config']['Labels'].get('com.docker.compose.project')==project and x['Config']['Labels'].get('com.docker.compose.service')=='postgres','container_owner')
        need(x['Image']==image and x['HostConfig']['NetworkMode']=='none' and not x['HostConfig']['PortBindings'] and not x['HostConfig']['Privileged'],'container_isolation')
        need(all(m['Type']=='volume' and m['Name']==project+'_db' and m['Destination']=='/var/lib/postgresql/data' for m in x['Mounts']),'container_mounts')
    return r

def require(result,label):
    need(result.ok,label);return result.stdout

def sql(rt,query):
    return require(rt.exec('postgres',['psql','-X','-qAt','-v','ON_ERROR_STOP=1','-U','fixture_admin','-d','fixture_db','-c',query]),'fixture_sql').strip()

def snapshot(rt):
    return {'data':json.loads(sql(rt,"SELECT json_build_object('records',(SELECT json_agg(r ORDER BY id) FROM records r),'attachments',(SELECT json_agg(a ORDER BY id) FROM attachments a),'seq',(SELECT json_build_array(last_value,is_called) FROM records_id_seq))")),
            'schema':json.loads(sql(rt,"SELECT json_agg(json_build_array(table_name,column_name,data_type,is_nullable,column_default) ORDER BY table_name,ordinal_position) FROM information_schema.columns WHERE table_schema='public' AND table_name IN ('records','attachments')")),
            'constraints':json.loads(sql(rt,"SELECT json_agg(json_build_array(conrelid::regclass::text,conname,pg_get_constraintdef(oid)) ORDER BY conname) FROM pg_constraint WHERE conrelid IN ('records'::regclass,'attachments'::regclass)"))}

def launch(instance,image,action):
    from kx_shared.paths import instance_compose_file
    from kx_shared.konnaxion_constants import docker_project_name
    from kx_agent.runtime.docker import runtime_for_instance
    project=docker_project_name(instance)
    need(re.fullmatch(r'konnaxion-k13-[0-9a-f]{16}-(src|dst)',project),'project_id')
    need(not any(resources(project).values()),'project_not_empty')
    path=instance_compose_file(instance);path.parent.mkdir(parents=True,exist_ok=True)
    doc={'services':{'postgres':{'image':'postgres:16','pull_policy':'never','network_mode':'none','environment':{'POSTGRES_USER':'fixture_admin','POSTGRES_DB':'fixture_db','POSTGRES_PASSWORD':secrets.token_hex(24),'POSTGRES_HOST_AUTH_METHOD':'scram-sha-256'},'command':['postgres','-c','max_prepared_transactions=0','-c','timezone=UTC'],'volumes':['db:/var/lib/postgresql/data'],'healthcheck':{'test':['CMD','pg_isready','-h','127.0.0.1','-U','fixture_admin','-d','fixture_db'],'interval':'1s','timeout':'3s','retries':60}}},'volumes':{'db':{}}}
    put(path,encode(doc));rt=runtime_for_instance(instance);rt.validate_available()
    try:
        require(rt.up(detach=True,services=['postgres'],no_build=True,remove_orphans=False,wait=True),'compose_up')
        check_resources(project,image,running=True)
        need(sql(rt,'SHOW server_version_num').startswith('16') and sql(rt,'SHOW max_prepared_transactions')=='0','postgres_profile')
        return action(rt)
    finally:
        # Never delete an unexpected project/container/volume. Fixture ID is unique
        # and the project was proved empty before any up.
        check_resources(project,image,running=False)
        require(rt.down(remove_orphans=False,volumes=True),'compose_down')
        need(not any(resources(project).values()),'fixture_cleanup')
        path.unlink(missing_ok=True)

def capture(root,source,image):
    from kx_shared.paths import instance_media_dir,instance_env_dir,instance_logs_dir
    from kx_agent.backups.executor import create_verified_instance_backup
    from kx_agent.backups.verify import verify_backup,BackupVerificationOptions
    media=instance_media_dir(source)
    put(media/'a.bin',b'Konnaxion media sample\x00\xff')
    put(media/'nested/b.bin',bytes(range(256)))
    secret=secrets.token_hex(24)
    put(instance_env_dir(source)/'fixture.env',('FIXTURE_SECRET='+secret+'\n').encode())
    put(instance_logs_dir(source)/'fixture.txt',b'Synthetic fixture log only\n')
    def run(rt):
        sql(rt,"CREATE TABLE records(id serial PRIMARY KEY,label text NOT NULL); CREATE TABLE attachments(id integer PRIMARY KEY, record_id integer NOT NULL REFERENCES records(id), locator text NOT NULL); INSERT INTO records(label) VALUES ('fixture alpha'),('fixture beta'); INSERT INTO attachments VALUES (1,1,'a.bin'),(2,2,'nested/b.bin');")
        before=snapshot(rt)
        result=create_verified_instance_backup(source,backup_class='manual',verify_after_create=True)
        need(result.verified,'owner_backup_verified')
        backup=result.backup_id;folder=Path(result.backup_path)
        need(folder==root/'backups'/source/'manual'/backup,'canonical_backup_path')
        verified=verify_backup(source,'manual',backup,options=BackupVerificationOptions(require_checksums=True,allow_missing_logs=False,allow_missing_env=False))
        need(verified.accepted,'owner_verifier')
        blobs,mediahash=validated_set(folder,source,backup)
        need(secret.encode() not in blobs['backup-manifest.json'],'secret_not_in_manifest')
        need(before==snapshot(rt),'source_snapshot_changed')
        need(mediahash=={p.relative_to(media).as_posix():sha(p.read_bytes()) for p in media.rglob('*') if p.is_file()},'source_media')
        return {'backup_id':backup,'snapshot':before,'media':mediahash,'hashes':{n:sha(v) for n,v in blobs.items()},'postgres_version':sql(rt,'SHOW server_version'),'source_unchanged':True,'backup_verified':True}
    return launch(source,image,run)

def restore(root,source,target,image,expected):
    from kx_agent.backups.verify import verify_backup,BackupVerificationOptions
    from kx_agent.backups.restore import make_restore_new_plan,RestoreRunner,RestoreOperationSet,_restore_media_archive
    from kx_shared.paths import instance_media_dir
    backup=expected['backup_id'];folder=root/'backups'/source/'manual'/backup
    blobs,mediahash=validated_set(folder,source,backup)
    need({n:sha(v) for n,v in blobs.items()}==expected['hashes'] and mediahash==expected['media'],'reconstructed_backup_binding')
    def verify(plan,artifacts):
        v=verify_backup(source,'manual',backup,options=BackupVerificationOptions(require_checksums=True,allow_missing_logs=False,allow_missing_env=False))
        return {'verified':v.accepted}
    plan=make_restore_new_plan(source_backup_id=backup,source_instance_id=source,new_instance_id=target,backup_class='manual',backup_dir=folder,requested_by='lot13-fixture')
    runner=RestoreRunner(RestoreOperationSet(verify_backup_func=verify))
    runner.preflight(plan)
    def run(rt):
        need(sql(rt,"SELECT count(*) FROM pg_tables WHERE schemaname='public'")=='0','empty_restore_target')
        require(rt.exec_from_file('postgres',['pg_restore','--exit-on-error','--no-owner','--no-acl','-U','fixture_admin','-d','fixture_db'],folder/'postgres.dump'),'native_restore')
        need(snapshot(rt)==expected['snapshot'],'restored_snapshot_equality')
        p=instance_media_dir(target);need(not p.exists(),'fresh_media_target')
        report=_restore_media_archive(folder/'media.tar.zst',p)
        need(report['files']==len(mediahash) and {f.relative_to(p).as_posix():sha(f.read_bytes()) for f in p.rglob('*') if f.is_file()}==mediahash,'restored_media_equality')
        return {'restore_plan_preflight':True,'database_equal':True,'media_equal':True,'restored_media_count':len(mediahash),'target_activation':False}
    return launch(target,image,run)

def main():
    phase,root_s,staged,token,expected_s,out=sys.argv[1:]
    root=Path(root_s).resolve();source='k13-'+token+'-src';target='k13-'+token+'-dst'
    need(re.fullmatch('[0-9a-f]{16}',token) and root.is_dir() and str(root)==os.environ['KX_ROOT'],'private_fixture_root')
    sys.path.insert(0,staged)
    from kx_shared.konnaxion_constants import KX_ROOT
    need(Path(KX_ROOT).resolve()==root,'canonical_root')
    image=local_context()
    result=capture(root,source,image) if phase=='capture' else restore(root,source,target,image,read(Path(expected_s)))
    put(Path(out),encode(result))
if __name__=='__main__':
    try:main()
    except Exception as exc:
        # Fixed diagnostic messages only; do not export secret-bearing subprocess output.
        msg=str(exc)
        print(json.dumps({'error_type':type(exc).__name__,'reason':msg if re.fullmatch(r'[a-z0-9_]{1,100}',msg) else 'see_local_stage'}),file=sys.stderr)
        sys.exit(1)
