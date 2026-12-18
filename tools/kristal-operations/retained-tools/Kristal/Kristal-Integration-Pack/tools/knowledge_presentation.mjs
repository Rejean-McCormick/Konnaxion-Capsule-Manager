// KU6-A. Reader-side, non-normative presentation planning; no I/O or authority.
export const FORMAT = 'koa.private-knowledge-presentation-plan/1';
export const KNOWLEDGE_LANGUAGES = Object.freeze(['fr','en','es','it','fi','de']);
export const UI_LANGUAGES = Object.freeze({light:KNOWLEDGE_LANGUAGES,kon:Object.freeze([...KNOWLEDGE_LANGUAGES,'nl','sv','da','no','nn','et','af','pt'])});
const OPS = ['health','capabilities','search','documents','resolve','knowledge','lexical','bridges'];
const ID_FIELDS = ['reader','dataset','namespace_id','graph_sha256','local_id'];
const FLAGS = Object.freeze({publication_authorized:false,semantic_authority:false,semantic_equivalence_approved:false,canonical_mutation:false});
const assert = (ok, msg) => {if (!ok) throw new TypeError(msg);};
const obj = x => x!==null && typeof x==='object' && !Array.isArray(x);
const validString = x => typeof x==='string' && x.length>0 && x.length<=1024;
const sha = x => typeof x==='string' && /^(sha256:)?[0-9a-f]{64}$/.test(x);
const own = (x,k) => Object.hasOwn(x,k);
const exactKeys = (x,keys) => obj(x) && Object.keys(x).length===keys.length && keys.every(k=>own(x,k));
const isReader = r => own(UI_LANGUAGES,r);
const stringList = x => Array.isArray(x) && x.every(validString) && new Set(x).size===x.length;
function capabilities(c) {
  assert(obj(c) && isReader(c.reader) && c.state==='READY' && c.transport==='PRIVATE_STDIO_JSONL' && c.authorization_policy==='TRUSTED_PARENT_PROCESS_FIXED_SCOPE','Capabilities not from KU5-E');
  assert(Object.entries(FLAGS).every(([k,v])=>c[k]===v),'Private capability flags required');
  assert(sha(c.registry_sha256)&&sha(c.ku3_sha256),'Generation pins required');
  assert(stringList(c.operations)&&OPS.every(op=>c.operations.includes(op))&&c.operations.length===OPS.length,'Unsupported operation contract');
  assert(stringList(c.languages)&&c.languages.length===KNOWLEDGE_LANGUAGES.length&&KNOWLEDGE_LANGUAGES.every(l=>c.languages.includes(l)),'Unsupported knowledge language contract');
  assert(stringList(c.notion_datasets)&&c.notion_datasets.length>0&&stringList(c.document_datasets),'Invalid scopes');
  return c;
}
function identity(c,i){
  assert(exactKeys(i,ID_FIELDS)&&ID_FIELDS.every(k=>validString(i[k]))&&i.reader===c.reader&&c.notion_datasets.includes(i.dataset)&&sha(i.graph_sha256)&&/^KQ[1-9][0-9]*$/.test(i.local_id),'Contextual identity required');
  return Object.fromEntries(ID_FIELDS.map(k=>[k,i[k]]));
}
export function languageSelection(reader,uiLocale,knowledgeLocale=null){
  assert(isReader(reader)&&UI_LANGUAGES[reader].includes(uiLocale),'Unsupported UI locale');
  assert(knowledgeLocale===null||KNOWLEDGE_LANGUAGES.includes(knowledgeLocale),'Unsupported knowledge locale');
  const selected=knowledgeLocale??(KNOWLEDGE_LANGUAGES.includes(uiLocale)?uiLocale:null);
  return {ui_locale:uiLocale,knowledge_locale:selected,state:selected===null?'EXPLICIT_KNOWLEDGE_LOCALE_REQUIRED':'READY',knowledge_options:[...KNOWLEDGE_LANGUAGES],automatic_translation:false};
}
// This is the existing structural reference, not a classifier. No profile inferred from labels.
export function structuralReference(contract,declaredId=null){
  assert(obj(contract)&&contract.format==='arketype.structural-profiles/0.1'&&contract.status==='non_normatif_detection_indicative'&&Array.isArray(contract.profiles)&&contract.profiles.length===19,'Unsupported Arketype contract');
  const profiles=contract.profiles;
  assert(profiles.every(p=>obj(p)&&/^ARK-\d{2}$/.test(p.id)&&validString(p.slug))&&new Set(profiles.map(p=>p.id)).size===19,'Invalid structural registry');
  if(declaredId===null)return {state:'NOT_PROVIDED',reference:null,authority:'DESIGN_ONLY'};
  const p=profiles.find(p=>p.id===declaredId);
  assert(p,'Unregistered structural profile');
  return {state:'CALLER_DECLARED_NOT_QUALIFIED',reference:{id:p.id,slug:p.slug,catalog_version:contract.catalog_version},authority:'DESIGN_ONLY'};
}
const tabs = Object.freeze(['understand','explore','sources']);
// Technical slot IDs are invariant across locales. UI translations live in each reader.
const slots = [
 ['native_definitions','understand','knowledge','native','NATIVE_SOURCE_DECLARED'],
 ['external_descriptions','understand','knowledge','external.description','EXTERNAL_OBSERVATION'],
 ['external_aliases','understand','knowledge','external.aliases','EXTERNAL_OBSERVATION'],
 ['lexical_observations','understand','lexical','lexical','LEXICAL_OBSERVATIONS_NOT_ADMISSIONS'],
 ['graph_navigation','explore',null,null,'EXISTING_READER_GRAPH'],
 ['shared_references','explore','bridges','links','SHARED_REFERENCE_NOT_EQUIVALENCE'],
 ['related_search','explore','search','hits','INDEX_EXCERPT_NOT_DEFINITION'],
 ['document_search','explore','documents','hits','DOCUMENT_INDEX_ONLY'],
 ['local_identity','sources','resolve','identity','CONTEXTUAL_IDENTITY'],
 ['mapping_evidence','sources','resolve','mapping','DECLARED_MAPPING_STATUS'],
 ['encyclopedic_references','sources','knowledge','encyclopedic','REFERENCES_NOT_ARTICLE_CONTENT'],
 ['lexical_evidence','sources','lexical','lexical','SOURCE_PROVENANCE'],
 ['generation_provenance','sources','health',null,'SESSION_GENERATIONS']
];
export function consultationPlan({capability,context,uiLocale,knowledgeLocale=null,structuralContract,declaredArchetype=null}){
  const c=capabilities(capability),i=identity(c,context),language=languageSelection(c.reader,uiLocale,knowledgeLocale);
  const structure=structuralReference(structuralContract,declaredArchetype);
  const sections=slots.map(([id,tab,op,field,meaning])=>({id,tab,operation:op,field,meaning,
    state:op===null?'DELEGATED_TO_EXISTING_READER':op==='documents'&&!c.document_datasets.length?'CORPUS_NOT_AVAILABLE':(['knowledge','lexical','search','documents'].includes(op)&&language.knowledge_locale===null)?'KNOWLEDGE_LOCALE_REQUIRED':'ON_DEMAND_NOT_LOADED'}));
  return {format:FORMAT,...FLAGS,reader:c.reader,identity:i,language,structure,tabs:[...tabs],sections,generation:{registry_sha256:c.registry_sha256,ku3_sha256:c.ku3_sha256},access_policy:'SERVER_AUTHORIZATION_REQUIRED',data_policy:'PRESERVE_SOURCE_STATUS_AND_LOCALE',presentation_only:true};
}
// Produces only request descriptors for the existing private same-origin route; no fetch.
// Caller must use current trusted capabilities and reauthorize in server. No query by Q.
export function requestFor({capability,context,uiLocale,knowledgeLocale=null},operation,options={}){
  const c=capabilities(capability),lang=languageSelection(c.reader,uiLocale,knowledgeLocale).knowledge_locale;
  assert(OPS.includes(operation)&&obj(options),'Unknown operation');
  const allowed=operation==='search'?['query','kind','limit','offset']:operation==='documents'?['query','limit','offset']:['knowledge','lexical','bridges'].includes(operation)?['limit','offset']:[];
  assert(Object.keys(options).every(k=>allowed.includes(k)),'Unsupported presentation option');
  const params={};
  if(['resolve','knowledge','lexical','bridges'].includes(operation))params.identity=identity(c,context);
  if(['search','documents','knowledge','lexical'].includes(operation)){assert(lang!==null,'Select knowledge locale');params.locale=lang;}
  if(['search','documents'].includes(operation)){
    assert(typeof options.query==='string'&&options.query.trim().length>0&&options.query.trim().length<=256,'Invalid search query');params.query=options.query.trim();
    if(operation==='documents')assert(c.document_datasets.length>0,'Document corpus not available');
    if(operation==='search'){
      const kind=options.kind??'all';assert(['all','notion','document'].includes(kind),'Invalid search kind');
      assert(kind!=='document'||c.document_datasets.length>0,'Document corpus not available');params.kind=c.document_datasets.length?kind:'notion';
    }
  }
  if(allowed.includes('limit')){
    const max=['search','documents'].includes(operation)?50:operation==='bridges'?100:25;
    const offsetMax=['search','documents'].includes(operation)?10000:1000000;
    const limit=options.limit??10,offset=options.offset??0;
    assert(Number.isInteger(limit)&&limit>=1&&limit<=max&&Number.isInteger(offset)&&offset>=0&&offset<=offsetMax,'Invalid pagination');params.limit=limit;params.offset=offset;
  }
  return {path:`/api/knowledge/v1/${operation}`,method:'POST',headers:{'Content-Type':'application/json','X-KOA-Knowledge':'1'},credentials:'same-origin',body:params};
}
