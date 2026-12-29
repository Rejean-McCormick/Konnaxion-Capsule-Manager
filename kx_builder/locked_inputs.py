"""Opt-in checked input bundle for the native Capsule Builder; not release admission."""
from __future__ import annotations
import hashlib,json,os,re,shutil
from pathlib import Path
from urllib.parse import urlsplit

class LockedInputError(ValueError):pass
def require(c,m):
    if not c:raise LockedInputError(m)
def sha(p):
    h=hashlib.sha256()
    with p.open('rb') as f:
        for b in iter(lambda:f.read(1024*1024),b''):h.update(b)
    return h.hexdigest()
def file(root,rel):
    require(re.fullmatch(r'[A-Za-z0-9._+%~/=-]+',rel) and not any(x in ('','..','.') for x in rel.split('/')),'Unsafe locked input path')
    p=root.joinpath(*rel.split('/'))
    require(p.is_file() and p.resolve().is_relative_to(root),'Missing or escaped locked input')
    for q in [p,*p.parents]:
        if q==root:break
        require(not q.is_symlink() and not getattr(q.lstat(),'st_file_attributes',0)&0x400,'Linked locked input')
    return p
def digest(x):return isinstance(x,str) and re.fullmatch('sha256:[a-f0-9]{64}',x) is not None
def load_locked_inputs():
    raw=os.getenv('KX_LOCKED_BUILD_INPUTS','').strip();expected=os.getenv('KX_LOCKED_BUILD_INPUTS_SHA256','').strip()
    if not raw and not expected:return None
    require(bool(raw) and re.fullmatch('[a-f0-9]{64}',expected),'Locked mode requires bundle and exact manifest SHA-256')
    root=Path(raw).resolve(strict=True);p=file(root,'manifest.json')
    require(sha(p)==expected,'Locked manifest drift')
    m=json.loads(p.read_bytes())
    require(m['format']=='kx.p006-locked-native-inputs/0.1','Unsupported locked input format')
    require(set(m['bases'])=={'python','node'} and all(digest(v['id']) and v['repo_digest']==f"{k}@{v['id']}" for k,v in m['bases'].items()),'Unexpected base identity')
    require(set(m['external_images'])=={'postgres:16','redis:7','traefik:v3.1','nginx:stable'} and all(digest(v) for v in m['external_images'].values()),'External image identity incomplete')
    require(len(m['files'])==98 and len([k for k in m['files'] if k.startswith('wheels/')])==83 and len([k for k in m['files'] if k.startswith('debs/')])==14 and 'backend-runtime-requirements.lock' in m['files'],'Unexpected locked file set')
    for rel,record in m['files'].items():
        require(rel in ('backend-runtime-requirements.lock',) or (rel.startswith('wheels/') and rel.endswith('.whl') and rel.count('/')==1) or (rel.startswith('debs/') and rel.endswith('.deb') and rel.count('/')==1),'Unexpected locked member')
        p=file(root,rel);require(p.stat().st_size==record['bytes'] and sha(p)==record['sha256'],'Locked input bytes changed: '+rel)
    require({p.name for p in (root/'wheels').iterdir()}=={k.split('/')[1] for k in m['files'] if k.startswith('wheels/')} and {p.name for p in (root/'debs').iterdir()}=={k.split('/')[1] for k in m['files'] if k.startswith('debs/')},'Unexpected additional package')
    return root,m,expected
def check_source_inputs(host,worlds_lock,m):
    require(worlds_lock['tree_sha256']==m['worlds_tree_sha256'] and worlds_lock['version']=='0.3.7','Worlds source lock changed')
    for rel,d in m['host_pins'].items():
        require(sha(file(host,rel))==d,'Pinned Host input changed: '+rel)
def stage_backend(context,source_dockerfile,inputs,m,manifest_hash,base_dir):
    """Build from checked package artifacts, not pip wheel/apt network resolution."""
    original=source_dockerfile.read_bytes()
    require(hashlib.sha256(original).hexdigest()==m['host_pins']['backend/compose/production/django/Dockerfile'],'Backend Dockerfile drift')
    raw=original.decode('utf-8-sig').replace('\r\n','\n')
    marker='COPY --chown=django:django ./compose/production/django/entrypoint /entrypoint'
    require(raw.count(marker)==1,'Owner Dockerfile runtime boundary changed')
    tail=raw[raw.index(marker):].replace('COPY --chown=django:django ./compose/', 'COPY --chown=django:django app/compose/').replace('COPY --chown=django:django . ${APP_HOME}', 'COPY --chown=django:django app/ ${APP_HOME}')
    require('COPY --chown=django:django app/ ${APP_HOME}' in tail and 'pip wheel' not in tail and 'apt-get update' not in tail,'Owner runtime copy contract changed')
    target=base_dir/'locked-backend';target.mkdir()
    shutil.move(str(context),str(target/'app'))
    stage=target/'locked';stage.mkdir()
    for rel,rec in m['files'].items():
        src=file(inputs,rel);dst=stage/rel;dst.parent.mkdir(parents=True,exist_ok=True);shutil.copyfile(src,dst)
        require(sha(dst)==rec['sha256'],'Staged package bytes differ')
    # Copy from the input stage via a transient BuildKit mount: avoid retaining package archives in final layers.
    # Recheck the installed package inventory, rather than trusting a successful pip exit.
    verifier = """import hashlib, importlib.metadata, json, re, subprocess
from pathlib import Path
expected={}
for line in Path('/locked/backend-runtime-requirements.lock').read_text().splitlines():
    m=re.fullmatch(r'([a-z0-9-]+)(?:\\[[^]]+\\])?==([^ ]+) --hash=sha256:[a-f0-9]{64}',line)
    if not m: raise RuntimeError('Unexpected runtime lock line')
    expected[m[1]]=m[2]
actual={re.sub('[-_.]+','-',d.metadata['Name'].lower()):d.version for d in importlib.metadata.distributions()}
if len(expected)!=83 or actual!=expected:raise RuntimeError('Built backend runtime inventory differs')
fmt='$'+'{Package}\\t'+'$'+'{Version}\\t'+'$'+'{Architecture}\\t'+'$'+'{db:Status-Abbrev}\\n'
inventory={}
for line in subprocess.check_output(['dpkg-query','-W','-f='+fmt],text=True).strip().splitlines():
    n,v,a,status=line.split('\\t')
    if status.strip()=='ii':inventory[n]={'version':v,'architecture':a}
digest=hashlib.sha256((json.dumps(inventory,sort_keys=True,indent=2)+'\\n').encode()).hexdigest()
if digest!=EXPECTED_OS:raise RuntimeError('Built backend system inventory differs')
"""
    (stage/'verify_runtime.py').write_text('EXPECTED_OS='+repr(m['os_inventory_after_sha256'])+'\n'+verifier,encoding='utf-8')
    recipe=f"""FROM {m['bases']['python']['repo_digest']} AS locked-inputs
COPY locked/ /locked/
FROM {m['bases']['python']['repo_digest']} AS python-run-stage
ARG BUILD_ENVIRONMENT=production
ARG APP_HOME=/app
ENV PYTHONUNBUFFERED=1 PYTHONDONTWRITEBYTECODE=1 BUILD_ENV=${{BUILD_ENVIRONMENT}}
WORKDIR ${{APP_HOME}}
RUN addgroup --system django && adduser --system --ingroup django django
RUN --mount=type=bind,from=locked-inputs,source=/locked,target=/locked,ro \\
    DEBIAN_FRONTEND=noninteractive dpkg --unpack /locked/debs/*.deb && \\
    DEBIAN_FRONTEND=noninteractive dpkg --configure -a && \\
    test -z "$(dpkg --audit)" && apt-get check && \\
    python -m pip --isolated --disable-pip-version-check install --no-cache-dir --no-index --only-binary=:all: --find-links=/locked/wheels --require-hashes -r /locked/backend-runtime-requirements.lock && \\
    python -m pip --isolated check && \
    python -I -B /locked/verify_runtime.py
LABEL org.konnaxion.p006.locked-inputs="{manifest_hash}"
"""+tail
    recipe_path=target/'Dockerfile.locked';recipe_path.write_text(recipe,encoding='utf-8')
    # Preserve the source context's exclusion patterns in the relocated app context.
    source_ignore=target/'app/.dockerignore'
    rules=[]
    if source_ignore.exists():
        for line in source_ignore.read_text(encoding='utf-8-sig').splitlines():
            if line and not line.startswith('#'):
                neg='!' if line.startswith('!') else ''
                pattern=line.removeprefix('!').lstrip('/')
                rules.extend([neg+'app/'+pattern,neg+'app/**/'+pattern])
    (target/'.dockerignore').write_text('\n'.join(rules)+'\napp/requirements/vendor/**\napp/**/.env*\n',encoding='utf-8')
    return target,recipe_path
_URL = re.compile(r'https?://[^\s\'"<>},]+')
def _url_type(url):
    try:
        u=urlsplit(url)
        if u.scheme!='https' or u.username or u.password or u.query or u.port not in (None,443):
            return 'blocked'
        if u.hostname=='registry.npmjs.org':return 'registry'
        if u.hostname=='playwright.dev':return 'documentary'
    except ValueError:
        pass
    return 'blocked'
def validate_frontend_lock_urls(raw):
    """Allow Playwright website links ONLY in direct package metadata scalars.

    The raw scan still covers comments/unused text; YAML node traversal also
    checks aliased scalar occurrences, mapping keys and all resolution fields.
    """
    import yaml
    from yaml.nodes import MappingNode,SequenceNode,ScalarNode
    try:
        tree=yaml.compose(raw,Loader=yaml.SafeLoader)
    except yaml.YAMLError as exc:
        raise LockedInputError('Malformed pnpm lock') from exc
    allowed=[];active=set();visits=0
    def walk(node,path):
        nonlocal visits
        visits+=1
        require(visits<=500000 and len(path)<=64 and id(node) not in active,'Unsupported cyclic or excessively complex pnpm lock')
        active.add(id(node))
        try:
            if isinstance(node,ScalarNode):
                documentary=(len(path)==3 and path[0]=='packages' and path[2] in ('deprecated','homepage','repository'))
                for match in _URL.finditer(node.value):
                    kind=_url_type(match.group())
                    require(kind=='registry' or (kind=='documentary' and documentary),'Non-public npm dependency URL in lock; owner review required')
                    if kind=='documentary':
                        allowed.append((node.start_mark.index,node.end_mark.index))
            elif isinstance(node,MappingNode):
                seen=set()
                for key,value in node.value:
                    require(isinstance(key,ScalarNode) and key.value not in seen,'Unsupported duplicate/complex pnpm lock key')
                    seen.add(key.value)
                    walk(key,path+('<mapping-key>',))
                    walk(value,path+(key.value,))
            elif isinstance(node,SequenceNode):
                for i,child in enumerate(node.value):walk(child,path+(str(i),))
        finally:active.remove(id(node))
    require(tree is not None,'Empty pnpm lock')
    walk(tree,())
    for match in _URL.finditer(raw):
        kind=_url_type(match.group())
        require(kind=='registry' or (kind=='documentary' and any(a<=match.start() and match.end()<=b for a,b in allowed)),'Non-public URL outside permitted package documentation')
    require(not re.search(r'(?im)(?:tarball|resolution|repo|repository)\s*:\s*[^\n]*(?:git\+|git@|ssh:|file:|link:)',raw),'Unsupported non-registry dependency')
def stage_frontend(context,lock,m,manifest_hash):
    # An exact lock pin is checked by the caller before this semantic source guard.
    raw=(context/'pnpm-lock.yaml').read_text(encoding='utf-8')
    validate_frontend_lock_urls(raw)
    require(lock['pnpm_version']=='10.20.0','Unexpected pnpm tool version')
    base=m['bases']['node']['repo_digest']
    recipe=f"""FROM {base} AS dependencies
WORKDIR /app
ENV COREPACK_ENABLE_DOWNLOAD_PROMPT=0 CI=1 NEXT_TELEMETRY_DISABLED=1 npm_config_registry=https://registry.npmjs.org
COPY package.json pnpm-lock.yaml ./
RUN corepack enable && test "$(pnpm --version)" = "10.20.0" && pnpm fetch --frozen-lockfile --ignore-scripts
FROM dependencies AS builder
ENV npm_config_offline=true
COPY . .
RUN --network=none pnpm install --offline --frozen-lockfile
ENV NODE_ENV=production NODE_OPTIONS=--max-old-space-size=4096
RUN --network=none pnpm build
FROM {base} AS runner
WORKDIR /app
ENV NODE_ENV=production PORT=3000 HOSTNAME=0.0.0.0 NEXT_TELEMETRY_DISABLED=1
COPY --from=builder /app/package.json ./package.json
COPY --from=builder /app/node_modules ./node_modules
COPY --from=builder /app/.next ./.next
RUN rm -rf ./.next/cache
COPY --from=builder /app/public ./public
COPY --from=builder /app/next.config.* ./
COPY --from=builder /app/env.mjs ./env.mjs
LABEL org.konnaxion.p006.locked-inputs="{manifest_hash}"
EXPOSE 3000
CMD ["node", "node_modules/next/dist/bin/next", "start", "-H", "0.0.0.0", "-p", "3000"]
"""
    out=context/'Dockerfile.capsule';out.write_text(recipe,encoding='utf-8');return out

def load_resume_plan():
    """Explicit, manifest-bound reuse of exactly the observed local image set."""
    raw=os.getenv('KX_LOCKED_RESUME_PLAN','').strip()
    expected=os.getenv('KX_LOCKED_RESUME_PLAN_SHA256','').strip()
    if not raw and not expected:return None
    require(bool(raw) and re.fullmatch('[a-f0-9]{64}',expected),'Resume requires a pinned plan')
    require(bool(os.getenv('KX_LOCKED_BUILD_INPUTS','').strip()),'Resume requires locked build inputs')
    p=Path(raw).resolve(strict=True)
    require(p.is_file() and sha(p)==expected,'Resume plan drift')
    m=json.loads(p.read_bytes())
    require(m['format'] in ('kx.p006-resume-image-export/0.1','kx.p006-resume-image-export/0.2') and m['locked_manifest_sha256']==os.getenv('KX_LOCKED_BUILD_INPUTS_SHA256','').strip(),'Resume plan not bound to exact build inputs')
    t=m['image_tags'];external={'traefik':'traefik:v3.1','postgres':'postgres:16','redis':'redis:7','media-nginx':'nginx:stable'}
    require(set(t)==set(external)|{'frontend-next','django-api','celeryworker','celerybeat','flower'} and all(t[k]==v for k,v in external.items()),'Resume service set changed')
    require(all(t[k]==t['django-api'] for k in ('celeryworker','celerybeat','flower')),'Resume backend aliases differ')
    suffix=t['django-api'].removeprefix('konnaxion/django-api:')
    require(t['django-api'].startswith('konnaxion/django-api:') and re.fullmatch(r'v14-build-[a-f0-9]{12}-[a-f0-9]{32}',suffix),'Resume must use scoped application tags')
    require(set(m['images'])==set(t.values()) and all(set(v)=={'general_id','amd64_id'} and all(digest(x) for x in v.values()) for v in m['images'].values()),'Resume image identities incomplete')
    if m['format']=='kx.p006-resume-image-export/0.1':
        require(t['frontend-next']=='konnaxion/frontend-next:'+suffix,'Resume must use same scoped application tags')
    else:
        # Separately rebuilt backend; the exact earlier frontend and external
        # image identities are retained. Require the original plan and exact
        # read-only backend probe receipt, not a caller-supplied label alone.
        prior_path=Path(os.getenv('KX_LOCKED_REPAIR_PRIOR_PLAN','')).resolve(strict=True)
        measured_path=Path(os.getenv('KX_LOCKED_REPAIR_MEASUREMENT','')).resolve(strict=True)
        repair=m['repair']
        require(prior_path.is_file() and measured_path.is_file() and sha(prior_path)==repair['prior_plan_sha256'] and sha(measured_path)==repair['measurement_sha256'],'Backend repair evidence drift')
        old=json.loads(prior_path.read_bytes());measured=json.loads(measured_path.read_bytes())
        require(old['format']=='kx.p006-resume-image-export/0.1' and old['locked_manifest_sha256']==m['locked_manifest_sha256'],'Backend repair prior plan mismatch')
        old_tag=old['image_tags']['django-api'];new_tag=t['django-api']
        require(new_tag!=old_tag and all(t[k]==old['image_tags'][k] for k in set(t)-{'django-api','celeryworker','celerybeat','flower'}),'Backend repair changed an unrelated service')
        require(all(m['images'][ref]==old['images'][ref] for ref in set(m['images'])-{new_tag}) and m['images'][new_tag]!=old['images'][old_tag],'Backend repair changed an unrelated identity or reused old backend')
        require(measured['format']=='orkestra.p006-locked-backend-template-measurement/0.1' and measured['status']=='all_selected_bytes_match' and measured['image']==new_tag and measured['identity']==m['images'][new_tag] and measured['locked_manifest_sha256']==m['locked_manifest_sha256'],'Backend repair measurement subject mismatch')
        require(measured['host_files']==419 and measured['worlds_files']==66 and measured['runtime_distributions']==83 and measured['cleanup_verified'] is True and measured['template_sha256']=='fde5e1f50416ff22132faab13fe8b88a605e3ddc804837c185761c6163517953','Backend repair proof incomplete')
    return m,expected
