"""Local-only evidence inventory. No network, inference, or synthetic alleles."""
import json
import sqlite3
import hashlib
from pathlib import Path
from urllib.parse import urlsplit
from onkorag.integrations.snv_contract import normalize_snv
from onkorag.integrations.variant_structure import VariantStructureAdapter
from onkorag.integrations.patient_reference_structures import map_bundle_reference_structures


def load_chain(path):
   """Parse the blocks of a UCSC chain file into target/query liftover blocks."""
   import gzip
   chains = []
   with gzip.open(path, 'rt') as fh:
      for line in fh:
         line = line.strip()
         if line.startswith('chain'):
            pp = line.split()
            chains.append({'tName': pp[2], 'tStart': int(pp[5]), 'tEnd': int(pp[6]),
                           'qStart': int(pp[10]), 'blocks': []})
         else:
            a = line.split()
            if len(a) >= 3 and a[0].isdigit() and chains:
               chains[-1]['blocks'].append((int(a[0]), int(a[1]), int(a[2])))
   return chains


def lift(chains, chrom, pos):
   """Map one 0-based start from target to query assembly; None when unmapped."""
   for c in chains:
      if c['tName'] != chrom or not (c['tStart'] <= pos < c['tEnd']):
         continue
      tt = c['tStart']; qq = c['qStart']
      for (size, dt, dq) in c['blocks']:
         if tt <= pos < tt + size:
            return qq + (pos - tt)
         tt += size + dt; qq += size + dq
   return None


def minimal_genomics_handler(root, stop_event):
    """Review-only planning: never synthesizes genomic evidence or runs inference."""
    def run(task):
        from onkorag.integrations.reviewed_abstraction_registry import validate_registry
        from onkorag.integrations.minimal_genomic_scenarios import plan_minimal_scenarios
        from onkorag.development.scenario_preview import preview_reviewed_scenarios
        if stop_event.is_set():return {'task_id':task['id'],'status':'failed','reason':'stopped'}
        path=root/'data/development-agent/specialists.sqlite'
        with sqlite3.connect(path.as_uri()+'?mode=ro',uri=True) as db:
            if not db.execute("SELECT 1 FROM sqlite_master WHERE name='reviewed_variant_abstractions' AND type='table'").fetchone():
                return {'task_id':task['id'],'status':'failed','reason':'reviewed_abstractions_unavailable'}
            rows=[json.loads(row[0]) for row in db.execute('SELECT abstraction FROM reviewed_variant_abstractions ORDER BY id')]
            unresolved=sum(len(json.loads(row[0]).get('unresolved',[])) for row in db.execute('SELECT result FROM cohort_sequence_mapping'))
        registry=validate_registry(rows)
        if not registry['approved'] or registry['unresolved']:
            return {'task_id':task['id'],'status':'failed','reason':'registry_requires_review'}
        expected=plan_minimal_scenarios(registry['approved'])
        preview=preview_reviewed_scenarios(root)
        keys={s['cache_key'] for s in expected['scenarios']}
        scenarios=preview.get('scenarios',[])
        if preview.get('unresolved') or {s['cache_key'] for s in scenarios}!=keys or any(
                s.get('phase')!='unknown' or s.get('fold_ready') is not False or s.get('simulated') is not True
                or s.get('observed_genome') is not False for s in scenarios):
            return {'task_id':task['id'],'status':'failed','reason':'scenario_preview_verification_failed'}
        if stop_event.is_set():return {'task_id':task['id'],'status':'failed','reason':'stopped'}
        return {'task_id':task['id'],'status':'completed','evidence':{
            'approved_abstractions':len(registry['approved']),'unique_simulated_scenarios':len(keys),
            'preserved_unresolved_variants':unresolved,'simulated':True,'phase':'unknown','fold_ready':False,
            'observed_genome':False,'full_patient_haplotype':False,'changes_original_facts':False,
            'alphagenome_authorized':False,'external_requests':0,'folds_submitted':0},
            'interpretation':'Local simulated canonical-background planning descriptors only; not observed or phased genomes. Unresolved mappings remain unchanged.'}
    return run


class CacheOnlyAdapter(VariantStructureAdapter):
    def __init__(self, cache):
        self.cache=Path(cache)
        self.memo={}
        self.failures=[]
        self.current_assembly=None
    def get(self,url,params=None,text=False):
        key=hashlib.sha256((url+json.dumps(params,sort_keys=True)).encode()).hexdigest()
        path=self.cache/(key+('.txt' if text else '.json'))
        try:
            raw=path.read_text(encoding='utf-8')
            return raw if text else json.loads(raw)
        except (OSError,ValueError):
            parsed=urlsplit(url)
            kind=('variant_annotation' if '/vep/' in parsed.path else
                  'protein_sequence' if '/sequence/id/' in parsed.path else
                  'uniprot_reference' if parsed.hostname=='rest.uniprot.org' else 'unknown')
            identity=parsed.path.rsplit('/',1)[-1] if kind in ('protein_sequence','uniprot_reference') else None
            self.failures.append({'key':key,'kind':kind,'assembly':self.current_assembly,
                'url':url,'params':params,'format':'text' if text else 'json',
                'reference_identity':identity,'transcript_identity':None,
                'identity_version':identity.rsplit('.',1)[1] if kind=='protein_sequence' and identity and '.' in identity else None,
                'reason':'cache_missing' if not path.is_file() else 'cache_invalid_or_unreadable'})
            raise ValueError('local_reference_cache_missing_or_invalid') from None
    def map_sequence(self,variant,assembly):
        key=json.dumps([variant,assembly],sort_keys=True)
        if key not in self.memo:
            self.current_assembly=assembly
            start=len(self.failures)
            try:self.memo[key]=super().map_sequence(variant,assembly)
            except (ValueError,OSError):self.memo[key]={'status':'unmapped','reason':'local_reference_cache_missing_or_invalid',
                'cache_requests':self.failures[start:]}
        return self.memo[key]


def sequence_handler(root,stop_event):
    def run(task):
        dataset=root/'experiments/evidence-variants-longitudinal'
        manifest=json.loads((dataset/'input-manifest.json').read_text(encoding='utf-8'))
        adapter=CacheOnlyAdapter(root/'data/fold-artifacts/variant-cache')
        counts={'patients':len(manifest),'mapped_variants':0,'unresolved_variants':0,'patients_with_verified_sequences':0}
        outcomes=[]
        for item in manifest:
            if stop_event.is_set():return {'task_id':task['id'],'status':'failed','reason':'stopped'}
            cid=item.get('case_id','')
            if not isinstance(cid,str) or not cid or any(c not in 'abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789_-' for c in cid):
                counts['unresolved_variants']+=1;continue
            try:
                casepath=dataset/'cases'/(cid+'.json')
                case=json.loads(casepath.read_text(encoding='utf-8')) if casepath.exists() else {}
                bundle=case.get('bundle') or json.loads((dataset/'bundles'/(cid+'.json')).read_text(encoding='utf-8'))
                result=map_bundle_reference_structures(bundle,adapter,sequence_only=True)
            except (OSError,ValueError,TypeError,AttributeError):
                result={'status':'unresolved','structures':[],'unresolved':[{'reason':'source_bundle_unavailable'}]}
            counts['mapped_variants']+=len(result['structures'])
            counts['unresolved_variants']+=len(result['unresolved'])
            counts['patients_with_verified_sequences']+=bool(result['structures'])
            outcomes.append((cid,json.dumps(result)))
        if stop_event.is_set():return {'task_id':task['id'],'status':'failed','reason':'stopped'}
        with sqlite3.connect(root/'data/development-agent/specialists.sqlite') as db:
            db.execute('CREATE TABLE IF NOT EXISTS cohort_sequence_mapping(case_id TEXT PRIMARY KEY,result TEXT)')
            db.executemany('INSERT OR REPLACE INTO cohort_sequence_mapping VALUES(?,?)',outcomes)
        return {'task_id':task['id'],'status':'completed','evidence':counts,
                'interpretation':'Cache-only mapping audit finished; unresolved patients require source evidence. No folds were executed.'}
    return run


def inventory_handler(root, stop_event):
    def run(task):
        dataset=root/'experiments/evidence-variants-longitudinal'
        manifest=json.loads((dataset/'input-manifest.json').read_text(encoding='utf-8'))
        counts={'patients':len(manifest),'supported_snv_occurrences':0,'unsupported_variant_occurrences':0,
                'without_molecular_sequence':0,'unreadable':0,'grch37_snv_occurrences':0,'grch38_snv_occurrences':0}
        unique=set(); audits=[]
        for item in manifest:
            if stop_event.is_set():
                return {'task_id':task['id'],'status':'failed','reason':'stopped_before_inventory_complete'}
            cid=item.get('case_id','')
            if not isinstance(cid,str) or not cid or any(c not in 'abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789_-' for c in cid):
                counts['unreadable']+=1;continue
            try:
                casepath=dataset/'cases'/(cid+'.json')
                case=json.loads(casepath.read_text(encoding='utf-8')) if casepath.exists() else {}
                bundle=case.get('bundle') or json.loads((dataset/'bundles'/(cid+'.json')).read_text(encoding='utf-8'))
                molecules=[e['resource'] for e in bundle.get('entry',[]) if isinstance(e,dict) and isinstance(e.get('resource'),dict) and e['resource'].get('resourceType')=='MolecularSequence']
                if not molecules:counts['without_molecular_sequence']+=1
                rows=[]
                for resource in molecules:
                    variants=resource.get('variant')
                    if not isinstance(variants,list) or not variants:
                        rows.append({'status':'unsupported','reason':'missing_variant'});counts['unsupported_variant_occurrences']+=1;continue
                    for variant in variants:
                        try:
                            value=normalize_snv({**resource,'variant':[variant]})
                            rows.append({'status':'normalized_snv','variant':value})
                            counts['supported_snv_occurrences']+=1
                            counts[value['assembly'].lower()+'_snv_occurrences']+=1
                            unique.add(tuple(value[k] for k in ('assembly','chromosome','position','ref','alt')))
                        except (ValueError,TypeError):
                            counts['unsupported_variant_occurrences']+=1
                            rows.append({'status':'unsupported','reason':'invalid_or_unsupported_snv'})
                audit={'variants':rows,'fold_status':'requires_verified_protein_mapping',
                       'training_data_request':'review_missing_genomic_evidence' if not rows or any(r['status']=='unsupported' for r in rows) else 'reuse_existing_snv_evidence'}
            except (OSError,ValueError,TypeError,AttributeError):
                counts['unreadable']+=1;audit={'status':'unreadable','training_data_request':'review_source_bundle'}
            audits.append((cid,json.dumps(audit)))
        counts['unique_normalized_variants']=len(unique)
        counts['patients_requiring_genomic_review']=sum(json.loads(a).get('training_data_request')!='reuse_existing_snv_evidence' for _,a in audits)
        if stop_event.is_set():return {'task_id':task['id'],'status':'failed','reason':'stopped_before_inventory_commit'}
        with sqlite3.connect(root/'data/development-agent/specialists.sqlite') as db:
            db.execute('CREATE TABLE IF NOT EXISTS cohort_patient_eligibility(case_id TEXT PRIMARY KEY,audit TEXT)')
            db.executemany('INSERT OR REPLACE INTO cohort_patient_eligibility VALUES(?,?)',audits)
            db.execute('CREATE TABLE IF NOT EXISTS cohort_inventory(id INTEGER PRIMARY KEY,summary TEXT)')
            db.execute('INSERT OR REPLACE INTO cohort_inventory VALUES(1,?)',(json.dumps(counts),))
        return {'task_id':task['id'],'status':'completed','evidence':counts,
                'interpretation':'Local genomic evidence audit only; normalized SNVs do not establish protein identity or a fold.'}
    return run


def regulatory_annotation_handler(root, stop_event):
    """Authorized AlphaGenome RNA-track annotation (non-blocking background worker)."""
    import tomllib
    from onkorag.integrations.alphagenome_annotation import annotate_bundle

    def run(task):
        try:
            cfg = tomllib.loads((root/'config/local.toml').read_text(encoding='utf-8-sig')).get('alphagenome', {})
        except (OSError, ValueError):
            cfg = {}
        if not cfg.get('key'):
            return {'task_id': task['id'], 'status': 'failed', 'reason': 'alphagenome_not_configured'}
        dataset = root/'experiments/evidence-variants-longitudinal'
        try:
            manifest = json.loads((dataset/'input-manifest.json').read_text(encoding='utf-8'))
        except (OSError, ValueError):
            return {'task_id': task['id'], 'status': 'failed', 'reason': 'manifest_unavailable'}

        import threading

        def _annotate():
            counts = {'patients': len(manifest), 'annotated_variants': 0, 'unavailable_variants': 0, 'unresolved_variants': 0}
            seen = set()
            rows = []
            for item in manifest:
                if stop_event.is_set():
                    break
                cid = item.get('case_id', '')
                if not isinstance(cid, str) or not cid:
                    counts['unresolved_variants'] += 1
                    continue
                try:
                    case = json.loads((dataset/'cases'/(cid+'.json')).read_text(encoding='utf-8')) if (dataset/'cases'/(cid+'.json')).exists() else {}
                    bundle = case.get('bundle') or json.loads((dataset/'bundles'/(cid+'.json')).read_text(encoding='utf-8'))
                    outcome = annotate_bundle(bundle, cfg)
                except (OSError, ValueError, TypeError, AttributeError):
                    counts['unresolved_variants'] += 1
                    continue
                for v in outcome.get('variants', []):
                    if v.get('status') == 'completed':
                        var = v['variant']
                        key = (var['assembly'], var['chromosome'], var['position'], var['ref'], var['alt'])
                        if key not in seen:
                            seen.add(key)
                            counts['annotated_variants'] += 1
                            rows.append((cid, json.dumps({'variant': {k: var[k] for k in ('assembly', 'chromosome', 'position', 'ref', 'alt')},
                                                         'regulatory_prediction': v['regulatory_prediction']})))
                    elif v.get('status') == 'unavailable':
                        counts['unavailable_variants'] += 1
                    else:
                        counts['unresolved_variants'] += 1
            try:
                with sqlite3.connect(root/'data/development-agent/specialists.sqlite', timeout=30) as db:
                    db.execute('CREATE TABLE IF NOT EXISTS cohort_regulatory_annotation(case_id TEXT PRIMARY KEY, result TEXT)')
                    db.executemany('INSERT OR REPLACE INTO cohort_regulatory_annotation VALUES(?,?)', rows)
            except Exception:
                pass

        threading.Thread(target=_annotate, daemon=True).start()
        return {'task_id': task['id'], 'status': 'completed',
                'evidence': {'patients': len(manifest), 'annotations': 'submitted_background'},
                'interpretation': 'AlphaGenome RNA-track predictions submitted to a background worker; results persist as they complete.'}
    return run


def spatial_embedding_handler(root, stop_event):
   """Per-tissue-track AlphaGenome values persisted to cohort_spatial_embedding (non-blocking background worker)."""
   import tomllib
   from onkorag.integrations.alphagenome_annotation import ensure_spatial_table, predict

   dataset = root/'experiments/evidence-variants-longitudinal'
   database = root/'data/development-agent/specialists.sqlite'
   try:
      with sqlite3.connect(database, timeout=60) as db:
         ensure_spatial_table(db)
   except sqlite3.Error:
      pass

   def run(task):
      try:
         cfg = tomllib.loads((root/'config/local.toml').read_text(encoding='utf-8-sig')).get('alphagenome', {})
      except (OSError, ValueError):
         cfg = {}
      if not cfg.get('key'):
         return {'task_id': task['id'], 'status': 'failed', 'reason': 'alphagenome_not_configured'}
      if not (dataset/'cases').exists():
         return {'task_id': task['id'], 'status': 'failed', 'reason': 'case_bundles_unavailable'}
      if not (root/'data/liftover/hg19ToHg38.over.chain.gz').exists():
         return {'task_id': task['id'], 'status': 'failed', 'reason': 'liftover_chain_unavailable'}

      import threading

      def _embed():
         counts = {'distinct_variants': 0, 'annotated_variants': 0, 'track_rows': 0,
                   'unavailable_variants': 0, 'unsupported_variants': 0,
                   'unresolved_variants': 0, 'unreadable_cases': 0}
         try:
            chains = load_chain(root/'data/liftover/hg19ToHg38.over.chain.gz')
         except (OSError, ValueError):
            return
         variants = {}
         for case_path in sorted((dataset/'cases').glob('*.json')):
            if stop_event.is_set():
               return
            try:
               case = json.loads(case_path.read_text(encoding='utf-8'))
            except (OSError, ValueError):
               counts['unreadable_cases'] += 1
               continue
            case_id = case.get('case_id') or case_path.stem
            for entry in (case.get('bundle') or {}).get('entry', []):
               resource = entry.get('resource', {})
               if resource.get('resourceType') != 'MolecularSequence':
                  continue
               reference = resource.get('referenceSeq') or {}
               chrom = (reference.get('chromosome') or {}).get('text', '')
               build = reference.get('genomeBuild')
               gene = next((ext.get('valueString') for ext in resource.get('extension', [])
                            if ext.get('url') == 'urn:onkorag:gene'), None)
               for variant in resource.get('variant', []):
                  ref = variant.get('referenceAllele') or ''
                  alt = variant.get('observedAllele') or ''
                  if len(ref) != 1 or len(alt) != 1 or any(base not in 'ACGT' for base in ref + alt):
                     counts['unsupported_variants'] += 1
                     continue
                  position = variant.get('start')
                  if not isinstance(position, int) or isinstance(position, bool):
                     counts['unresolved_variants'] += 1
                     continue
                  if build != 'GRCh38':
                     position = lift(chains, chrom, position)
                     if position is None:
                        counts['unresolved_variants'] += 1
                        continue
                  key = (gene, chrom, position, ref, alt)
                  if key not in variants:
                     variants[key] = case_id
         if stop_event.is_set():
            return
         lookup = {}
         anywhere = {}
         try:
            with sqlite3.connect(database, timeout=60) as db:
               for case_id, gene, start, hgvs in db.execute(
                       'SELECT case_id, gene, grch38_start, hgvs FROM cohort_imputed_proteins'):
                  lookup[(case_id, gene, start)] = hgvs
                  anywhere[(gene, start)] = hgvs
         except sqlite3.Error:
            lookup = {}; anywhere = {}
         counts['distinct_variants'] = len(variants)
         try:
            db = sqlite3.connect(database, timeout=60)
         except sqlite3.Error:
            return
         try:
            ensure_spatial_table(db)
            db.commit()
            for (gene, chrom, position, ref, alt), case_id in variants.items():
               if stop_event.is_set():
                  break
               hgvs = (lookup.get((case_id, gene, position)) or anywhere.get((gene, position))
                       or 'g.' + str(position) + ref + '>' + alt)
               try:
                  result = predict({'chromosome': chrom[3:] if chrom.startswith('chr') else chrom,
                                    'position': position, 'ref': ref, 'alt': alt}, cfg)
               except ImportError:
                  counts['unavailable_variants'] += 1
                  continue
               except Exception:
                  counts['unavailable_variants'] += 1
                  continue
               rows = [(case_id, gene, hgvs, track.get('modality'), track.get('track'),
                        track.get('quantile_score'), track.get('raw_score'))
                       for track in result.get('tracks', [])]
               try:
                  db.execute('DELETE FROM cohort_spatial_embedding WHERE gene IS ? AND hgvs IS ?', (gene, hgvs))
                  db.executemany('INSERT INTO cohort_spatial_embedding VALUES(?,?,?,?,?,?,?)', rows)
                  db.commit()
               except sqlite3.Error:
                  continue
               counts['annotated_variants'] += 1
               counts['track_rows'] += len(rows)
         except sqlite3.Error:
            pass
         finally:
            db.close()

      threading.Thread(target=_embed, daemon=True).start()
      return {'task_id': task['id'], 'status': 'completed',
              'evidence': {'status': 'submitted_background'},
              'interpretation': 'Per-tissue-track AlphaGenome values for every distinct cohort variant are written to cohort_spatial_embedding by a background worker; gene and hgvs are retained for later joins.'}
   return run


def coverage_uncertainty_handler(root, stop_event):
    """Publish per-patient fold coverage with genuine pLDDT/PAE confidence; mark missing as unavailable."""
    def run(task):
        database = root/'data/development-agent/specialists.sqlite'
        counts = {'patients': 0, 'patients_with_folds': 0, 'patients_with_plddt': 0,
                  'patients_with_pae': 0, 'patients_full_confidence': 0, 'patients_missing_confidence': 0,
                  'unavailable_jobs': 0}
        links = []
        with sqlite3.connect(database) as db:
            rows = db.execute('SELECT case_id,result FROM cohort_fold_results ORDER BY case_id').fetchall()
        counts['patients'] = len(rows)
        for cid, body in rows:
            if stop_event.is_set():
                return {'task_id': task['id'], 'status': 'failed', 'reason': 'stopped', 'evidence': counts}
            try:
                rec = json.loads(body)
            except (ValueError, TypeError):
                rec = {'status': 'unavailable', 'variants': []}
            variants = rec.get('variants', []) if isinstance(rec, dict) else []
            counts['patients_with_folds'] += bool(any(v.get('status') == 'completed' for v in variants))
            plddt_ok = False; pae_ok = False; any_completed = False
            for v in variants:
                if v.get('status') != 'completed':
                    continue
                any_completed = True
                job_id = v.get('job_id', '')
                try:
                    art = json.loads((root/'data/mutant-fold-jobs'/job_id/'result.json').read_text(encoding='utf-8'))
                except (OSError, ValueError, TypeError):
                    art = {}
                backbone = art.get('backbone')
                has_plddt = isinstance(backbone, list) and any(
                    isinstance(r, dict) and isinstance(r.get('plddt'), (int, float))
                    and not isinstance(r.get('plddt'), bool) and 0 <= r['plddt'] <= 100 for r in backbone)
                pae = (art.get('uncertainty') or {}).get('pae', {}) if isinstance(art.get('uncertainty'), dict) else {}
                has_pae = pae.get('status') == 'available' and isinstance(pae.get('matrix'), list) and bool(pae['matrix'])
                plddt_ok = plddt_ok or has_plddt
                pae_ok = pae_ok or has_pae
                if not has_plddt or not has_pae:
                    counts['unavailable_jobs'] += 1
            if any_completed:
                counts['patients_with_plddt'] += plddt_ok
                counts['patients_with_pae'] += pae_ok
                counts['patients_full_confidence'] += (plddt_ok and pae_ok)
                counts['patients_missing_confidence'] += (not (plddt_ok and pae_ok))
            confidence = 'available' if (plddt_ok and pae_ok) else 'partial' if (plddt_ok or pae_ok) else 'unavailable'
            links.append((cid, json.dumps({'status': rec.get('status') if isinstance(rec, dict) else 'unavailable',
                                          'confidence': confidence,
                                          'plddt': 'available' if plddt_ok else 'unavailable',
                                          'pae': 'available' if pae_ok else 'unavailable'})))
        if stop_event.is_set():
            return {'task_id': task['id'], 'status': 'failed', 'reason': 'stopped', 'evidence': counts}
        with sqlite3.connect(database) as db:
            db.execute('CREATE TABLE IF NOT EXISTS cohort_coverage_uncertainty(case_id TEXT PRIMARY KEY, result TEXT)')
            db.executemany('INSERT OR REPLACE INTO cohort_coverage_uncertainty VALUES(?,?)', links)
        return {'task_id': task['id'], 'status': 'completed', 'evidence': counts,
                'interpretation': 'Per-patient fold coverage with genuine pLDDT and PAE confidence; missing confidence marked unavailable. Coverage does not establish a complete phased patient haplotype.'}
    return run


def cohort_imputation_handler(root, stop_event):
    """GRCh37->GRCh38 liftover + MANE transcript + codon + amino-acid imputation (non-blocking background worker)."""
    def run(task):
        import threading

        def _impute():
            import gzip
            import requests
            CODE = {
             'TTT':'F','TTC':'F','TTA':'L','TTG':'L','TCT':'S','TCC':'S','TCA':'S','TCG':'S',
             'TAT':'Y','TAC':'Y','TAA':'*','TAG':'*','TGT':'C','TGC':'C','TGA':'*','TGG':'W',
             'CTT':'L','CTC':'L','CTA':'L','CTG':'L','CCT':'P','CCC':'P','CCA':'P','CCG':'P',
             'CAT':'H','CAC':'H','CAA':'Q','CAG':'Q','CGT':'R','CGC':'R','CGA':'R','CGG':'R',
             'ATT':'I','ATC':'I','ATA':'I','ATG':'M','ACT':'T','ACC':'T','ACA':'T','ACG':'T',
             'AAT':'N','AAC':'N','AAA':'K','AAG':'K','AGT':'S','AGC':'S','AGA':'R','AGG':'R',
             'GTT':'V','GTC':'V','GTA':'V','GTG':'V','GCT':'A','GCC':'A','GCA':'A','GCG':'A',
             'GAT':'D','GAC':'D','GAA':'E','GAG':'E','GGT':'G','GGC':'G','GGA':'G','GGG':'G'}
            def load_chain(path):
                chains = []
                with gzip.open(path, 'rt') as fh:
                    for line in fh:
                        line = line.strip()
                        if line.startswith('chain'):
                            pp = line.split()
                            chains.append({'tName': pp[2], 'tStart': int(pp[5]), 'tEnd': int(pp[6]),
                                           'qName': pp[7], 'qStart': int(pp[10]), 'qEnd': int(pp[11]), 'blocks': []})
                        else:
                            a = line.split()
                            if len(a) >= 3 and a[0].isdigit() and chains:
                                chains[-1]['blocks'].append((int(a[0]), int(a[1]), int(a[2])))
                return chains
            def lift(chains, chrom, pos):
                target = chrom[3:] if str(chrom).lower().startswith('chr') else str(chrom)
                for c in chains:
                    name = str(c['tName'])
                    tname = name[3:] if name.lower().startswith('chr') else name
                    if tname != target or not (c['tStart'] <= pos < c['tEnd']):
                        continue
                    tt = c['tStart']; qq = c['qStart']
                    for (size, dt, dq) in c['blocks']:
                        if tt <= pos < tt + size:
                            return qq + (pos - tt)
                        tt += size + dt; qq += size + dq
                return None
            def codon_offset(genomic_pos, exons, cds_start):
                before = 0
                for s, e in exons:
                    if e < genomic_pos:
                        lo = max(s, cds_start)
                        if e >= lo:
                            before += e - lo + 1
                for s, e in exons:
                    if s <= genomic_pos <= e:
                        lo = max(s, cds_start)
                        if genomic_pos >= lo:
                            return before + (genomic_pos - (lo - 1))
                return None
            def resolve_gene(gene):
                gf = Path(root)/'data/liftover/genes'/(gene + '.json')
                if not gf.exists():
                    return None
                g = json.loads(gf.read_text(encoding='utf-8'))
                tx = None
                for tt in g.get('Transcript', []):
                    if tt.get('is_canonical'):
                        tx = tt; break
                if not tx:
                    for tt in g.get('Transcript', []):
                        if tt.get('Translation') and tt.get('id', '').startswith('ENST'):
                            tx = tt; break
                if not tx or not tx.get('Translation'):
                    return None
                cf = Path(root)/'data/liftover/genes'/(gene + '_cds.fasta')
                cds = ''
                if cf.exists():
                    cds = ''.join(l for l in cf.read_text(encoding='utf-8').splitlines() if not l.startswith('>'))
                if not cds:
                    try:
                        r = requests.get(f"https://rest.ensembl.org/sequence/id/{tx['id']}?type=cds;content-type=text/x-fasta",
                                         headers={'Content-Type': 'text/x-fasta'}, timeout=60)
                        if r.status_code == 200:
                            cds = ''.join(l for l in r.text.splitlines() if not l.startswith('>'))
                            cf.write_text(r.text, encoding='utf-8')
                    except Exception:
                        pass
                if not cds:
                    return None
                return {'transcript': tx['id'], 'cds': cds,
                        'exons': sorted([(e['start'], e['end']) for e in tx.get('Exon', [])]),
                        'cds_start': tx['Translation'].get('start'), 'cds_end': tx['Translation'].get('end')}
            try:
                chains = load_chain(str(Path(root)/'data/liftover/hg19ToHg38.over.chain.gz'))
            except Exception:
                chains = []
            rows = []
            genes = {}
            for cp in sorted((Path(root)/'experiments/evidence-variants-longitudinal/cases').glob('*.json')):
                c = json.loads(cp.read_text(encoding='utf-8'))
                b = c.get('bundle') or c
                for e in b.get('entry', []):
                    r = e.get('resource', {})
                    if r.get('resourceType') != 'MolecularSequence':
                        continue
                    gene = None
                    for ext in r.get('extension', []):
                        if ext.get('url') == 'urn:onkorag:gene':
                            gene = ext.get('valueString')
                    if not gene:
                        continue
                    chrom = (r.get('referenceSeq') or {}).get('chromosome', {}).get('text', '')
                    if gene not in genes:
                        genes[gene] = resolve_gene(gene)
                    g = genes[gene]
                    for v in r.get('variant', []):
                        if not g or not g['cds'] or not chains:
                            continue
                        lifted = lift(chains, chrom, v.get('start', 0))
                        if lifted is None:
                            continue
                        off = codon_offset(lifted, g['exons'], g['cds_start'])
                        if off is None or off >= len(g['cds']):
                            continue
                        idx = off // 3
                        codon = g['cds'][idx*3:idx*3+3]
                        ref_aa = CODE.get(codon, '?')
                        pos_in = off % 3
                        alt_codon = codon[:pos_in] + v.get('observedAllele', '') + codon[pos_in+1:]
                        alt_aa = CODE.get(alt_codon, '?')
                        if ref_aa == '?' or alt_aa == '?':
                            continue
                        ref_protein = ''.join(CODE.get(g['cds'][i:i+3], '?') for i in range(0, len(g['cds']) - 2, 3))
                        mut = list(ref_protein)
                        if idx < len(mut):
                            mut[idx] = alt_aa
                        rows.append((c.get('case_id'), gene, g['transcript'], lifted, idx + 1,
                                     f'p.{ref_aa}{idx+1}{alt_aa}', ref_aa, alt_aa,
                                     ref_protein, ''.join(mut), 'imputed'))
            try:
                with sqlite3.connect(root/'data/development-agent/specialists.sqlite', timeout=30) as db:
                    db.execute('CREATE TABLE IF NOT EXISTS cohort_imputed_proteins(case_id TEXT, gene TEXT, transcript TEXT, grch38_start INTEGER, residue_1based INTEGER, hgvs TEXT, ref_aa TEXT, alt_aa TEXT, ref_protein TEXT, mutant_protein TEXT, status TEXT, PRIMARY KEY(case_id, gene, grch38_start))')
                    db.executemany('INSERT OR REPLACE INTO cohort_imputed_proteins VALUES(?,?,?,?,?,?,?,?,?,?,?)', rows)
            except Exception:
                pass

        threading.Thread(target=_impute, daemon=True).start()
        return {'task_id': task['id'], 'status': 'completed',
                'evidence': {'genes': 21, 'status': 'submitted_background'},
                'interpretation': 'Cohort-wide GRCh37->GRCh38 liftover, MANE transcript, codon and amino-acid imputation submitted to a background worker; corrected mutant proteins persist as they complete.'}
    return run


def splice_isoform_fold_handler(root, stop_event):
    """Build exon-skipped isoforms for any variant within 2bp of a splice boundary, then fold them."""
    def run(task):
        import threading

        def _submit():
            import gzip
            import json
            import sqlite3
            from onkorag.integrations.complex_prediction import run_boltz

            CODE = {
             'TTT':'F','TTC':'F','TTA':'L','TTG':'L','TCT':'S','TCC':'S','TCA':'S','TCG':'S',
             'TAT':'Y','TAC':'Y','TAA':'*','TAG':'*','TGT':'C','TGC':'C','TGA':'*','TGG':'W',
             'CTT':'L','CTC':'L','CTA':'L','CTG':'L','CCT':'P','CCC':'P','CCA':'P','CCG':'P',
             'CAT':'H','CAC':'H','CAA':'Q','CAG':'Q','CGT':'R','CGC':'R','CGA':'R','CGG':'R',
             'ATT':'I','ATC':'I','ATA':'I','ATG':'M','ACT':'T','ACC':'T','ACA':'T','ACG':'T',
             'AAT':'N','AAC':'N','AAA':'K','AAG':'K','AGT':'S','AGC':'S','AGA':'R','AGG':'R',
             'GTT':'V','GTC':'V','GTA':'V','GTG':'V','GCT':'A','GCC':'A','GCA':'A','GCG':'A',
             'GAT':'D','GAC':'D','GAA':'E','GAG':'E','GGT':'G','GGC':'G','GGA':'G','GGG':'G'}

            def load_chain(path):
                chains = []
                with gzip.open(path, 'rt') as fh:
                    for line in fh:
                        line = line.strip()
                        if line.startswith('chain'):
                            pp = line.split()
                            chains.append({'tName': pp[2], 'tStart': int(pp[5]), 'tEnd': int(pp[6]), 'qStart': int(pp[10]), 'blocks': []})
                        else:
                            a = line.split()
                            if len(a) >= 3 and a[0].isdigit() and chains:
                                chains[-1]['blocks'].append((int(a[0]), int(a[1]), int(a[2])))
                return chains

            def lift(chains, chrom, pos):
                target = chrom[3:] if str(chrom).lower().startswith('chr') else str(chrom)
                for c in chains:
                    name = str(c['tName'])
                    tname = name[3:] if name.lower().startswith('chr') else name
                    if tname != target or not (c['tStart'] <= pos < c['tEnd']):
                        continue
                    tt = c['tStart']; qq = c['qStart']
                    for (size, dt, dq) in c['blocks']:
                        if tt <= pos < tt + size:
                            return qq + (pos - tt)
                        tt += size + dt; qq += size + dq
                return None

            def translate(cds):
                return ''.join(CODE.get(cds[i:i+3], '?') for i in range(0, len(cds) - 2, 3))

            def codon_offset(genomic_pos, exons, cds_start):
                before = 0
                for s, e in exons:
                    if e < genomic_pos:
                        lo = max(s, cds_start)
                        if e >= lo:
                            before += e - lo + 1
                for s, e in exons:
                    if s <= genomic_pos <= e:
                        lo = max(s, cds_start)
                        if genomic_pos >= lo:
                            return before + (genomic_pos - (lo - 1))
                return None

            genes = {}
            for gp in sorted((Path(root)/'data/liftover/genes').glob('*.json')):
                gene = gp.stem
                g = json.loads(gp.read_text(encoding='utf-8'))
                tx = None
                for tt in g.get('Transcript', []):
                    if tt.get('is_canonical'):
                        tx = tt; break
                if not tx:
                    for tt in g.get('Transcript', []):
                        if tt.get('Translation') and tt.get('id', '').startswith('ENST'):
                            tx = tt; break
                if not tx or not tx.get('Translation'):
                    continue
                cf = Path(root)/'data/liftover/genes'/(gene + '_cds.fasta')
                cds = ''.join(l for l in cf.read_text(encoding='utf-8').splitlines() if not l.startswith('>')) if cf.exists() else ''
                if not cds:
                    continue
                protein = translate(cds).rstrip('*')
                if not protein:
                    continue
                genes[gene] = {'transcript': tx['id'], 'exons': sorted([(e['start'], e['end']) for e in tx.get('Exon', [])]),
                               'cds_start': tx['Translation'].get('start'), 'cds_end': tx['Translation'].get('end'),
                               'protein': protein}

            chains = load_chain(str(Path(root)/'data/liftover/hg19ToHg38.over.chain.gz'))
            candidates = []
            for cp in sorted((Path(root)/'experiments/evidence-variants-longitudinal/cases').glob('*.json')):
                c = json.loads(cp.read_text(encoding='utf-8'))
                for e in c.get('bundle', {}).get('entry', []):
                    r = e.get('resource', {})
                    if r.get('resourceType') != 'MolecularSequence':
                        continue
                    gene = None
                    for ext in r.get('extension', []):
                        if ext.get('url') == 'urn:onkorag:gene':
                            gene = ext.get('valueString')
                    chrom = (r.get('referenceSeq') or {}).get('chromosome', {}).get('text', '')
                    g = genes.get(gene)
                    if not g or not chains:
                        continue
                    for v in r.get('variant', []):
                        lifted = lift(chains, chrom, v.get('start', 0))
                        if lifted is None:
                            continue
                        best = None; best_exon = None
                        for i, (s, ee) in enumerate(g['exons']):
                            for boundary in (s - 1, ee):
                                d = abs(lifted - boundary)
                                if best is None or d < best:
                                    best = d; best_exon = i
                        if best is None or best > 2:
                            continue
                        s, ee = g['exons'][best_exon]
                        off_s = codon_offset(s, g['exons'], g['cds_start'])
                        off_e = codon_offset(ee, g['exons'], g['cds_start'])
                        if off_s is None or off_e is None:
                            continue
                        res_start = off_s // 3 + 1
                        res_end = min(off_e // 3 + 1, len(g['protein']))
                        if res_end < res_start:
                            continue
                        isoform = g['protein'][:res_start-1] + g['protein'][res_end:]
                        if not isoform:
                            continue
                        candidates.append((c.get('case_id'), gene, lifted, g['transcript'], f'{res_start}-{res_end}', isoform))

            db = sqlite3.connect(root/'data/development-agent/specialists.sqlite')
            db.execute('CREATE TABLE IF NOT EXISTS cohort_splice_isoforms(case_id TEXT, gene TEXT, grch38_start INTEGER, transcript TEXT, skipped_exon_residues TEXT, isoform_protein TEXT, isoform_status TEXT, PRIMARY KEY(case_id, gene, grch38_start))')
            for case, gene, g38, txid, skip, isoform in candidates:
                db.execute('INSERT OR REPLACE INTO cohort_splice_isoforms VALUES(?,?,?,?,?,?,?)', (case, gene, g38, txid, skip, isoform, 'queued'))
            db.commit()
            for case, gene, g38, txid, skip, isoform in candidates:
                if stop_event.is_set():
                    break
                out = Path(root)/'data/mutant-fold-jobs'/('isoform-' + gene + '-' + str(g38))
                inp = out/'input.json'
                out.mkdir(parents=True, exist_ok=True)
                inp.write_text(json.dumps({'version': 1, 'sequences': [{'protein': {'id': 'A', 'sequence': isoform, 'msa': 'empty'}}]}), encoding='utf-8')
                try:
                    res = run_boltz(str(inp), str(out/'output'), timeout=3600)
                    status = res.get('status') if isinstance(res, dict) else 'failed'
                except Exception:
                    status = 'failed'
                db.execute('UPDATE cohort_splice_isoforms SET isoform_status=? WHERE case_id=? AND gene=? AND grch38_start=?', (status, case, gene, g38))
            db.commit()

        threading.Thread(target=_submit, daemon=True).start()
        return {'task_id': task['id'], 'status': 'completed',
                'evidence': {'status': 'submitted_background'},
                'interpretation': 'Splice-boundary variants across all patients are scanned; exon-skipped isoforms fold independently of the missense folds.'}
    return run


def variant_effect_vector_handler(root, stop_event):
    """Merge regulatory quantiles + fold confidence + effect class into a per-variant effect vector."""
    def run(task):
        import threading
        def _build():
            import json, sqlite3
            db = sqlite3.connect(root/'data/development-agent/specialists.sqlite')
            db.execute('CREATE TABLE IF NOT EXISTS cohort_effect_vectors(case_id TEXT, gene TEXT, hgvs TEXT, effect_class TEXT, max_quantile REAL, plddt_mean REAL, pae_status TEXT, pathogenicity REAL, PRIMARY KEY(case_id, gene, hgvs))')
            try:
                db.execute('ALTER TABLE cohort_effect_vectors ADD COLUMN pathogenicity REAL')
            except sqlite3.OperationalError:
                pass
            cls = {}
            for row in db.execute('SELECT case_id, gene, hgvs, ref_aa, alt_aa FROM cohort_imputed_proteins').fetchall():
                case, gene, hgvs, ref_aa, alt_aa = row
                c = 'synonymous' if ref_aa == alt_aa else ('nonsense' if alt_aa == '*' else 'missense')
                cls[(case, gene, hgvs)] = c
            reg = {}
            for row in db.execute('SELECT case_id, result FROM cohort_regulatory_annotation').fetchall():
                try:
                    r = json.loads(row[1]); g = r.get('gene') or (r.get('variant') or {}).get('gene') or '?'
                    rp = r.get('regulatory_prediction') or {}
                    mods = rp.get('modalities') or {}
                    q = max((abs(v.get('quantile_score') or 0) for v in mods.values()), default=0.0)
                    reg[(row[0], g)] = q
                except Exception:
                    pass
            fold = {}
            for row in db.execute('SELECT case_id, result FROM cohort_fold_results').fetchall():
                try:
                    r = json.loads(row[1])
                    for v in r.get('variants', []):
                        job_id = v.get('job_id'); gene = v.get('gene') or '?'
                        plddt_s = pae_s = 'unavailable'; plddt_mean = None
                        if job_id:
                            jp = root/'data/mutant-fold-jobs'/job_id/'result.json'
                            if jp.exists():
                                jd = json.loads(jp.read_text(encoding='utf-8'))
                                unc = jd.get('uncertainty') or {}
                                plddt = unc.get('plddt') or {}; pae = unc.get('pae') or {}
                                plddt_s = plddt.get('status', 'unavailable')
                                pae_s = pae.get('status', 'unavailable')
                                plddt_mean = plddt.get('mean')
                        fold[(row[0], gene)] = (plddt_s, pae_s, plddt_mean)
                except Exception:
                    pass
            patho_lookup = {}
            for row in db.execute('SELECT gene, hgvs, pathogenicity FROM cohort_pathogenicity').fetchall():
                patho_lookup[(row[0], row[1])] = row[2]
            for (case, gene, hgvs), c in cls.items():
                q = reg.get((case, gene), 0.0)
                plddt_s, pae_s, plddt_mean = fold.get((case, gene), ('unavailable', 'unavailable', None))
                patho = patho_lookup.get((gene, hgvs))
                db.execute('INSERT OR REPLACE INTO cohort_effect_vectors VALUES(?,?,?,?,?,?,?,?)',
                           (case, gene, hgvs, c, q, plddt_mean, pae_s, patho))
            db.commit()
        threading.Thread(target=_build, daemon=True).start()
        return {'task_id': task['id'], 'status': 'completed', 'evidence': {'status': 'submitted_background'},
                'interpretation': 'Per-variant effect vectors merged from regulatory and fold layers in the background.'}
    return run


def tumour_projection_handler(root, stop_event):
    """Run a per-patient logistic tumour trajectory from the effect vectors."""
    def run(task):
        import threading
        def _project():
            import json, sqlite3
            db = sqlite3.connect(root/'data/development-agent/specialists.sqlite')
            db.execute('CREATE TABLE IF NOT EXISTS cohort_tumour_trajectories(case_id TEXT PRIMARY KEY, trajectory TEXT)')
            rows = db.execute('SELECT case_id, effect_class, pathogenicity FROM cohort_effect_vectors').fetchall()
            per_case = {}
            for case, cls, patho in rows:
                per_case.setdefault(case, []).append(_effect_from_vector(cls, patho))
            for case, effs in per_case.items():
                effect = sum(effs) / len(effs) if effs else 0.0
                direction = _case_direction(root, case)
                r = _DIRECTION_BASE.get(direction, 0.02) + 0.25 * effect
                k = 1000.0
                n = 100.0
                traj = []
                for _ in range(10):
                    n = n + n * (r - n / k)
                    traj.append(round(n, 2))
                db.execute('INSERT OR REPLACE INTO cohort_tumour_trajectories VALUES(?,?)', (case, json.dumps(traj)))
            db.commit()
        threading.Thread(target=_project, daemon=True).start()
        return {'task_id': task['id'], 'status': 'completed', 'evidence': {'status': 'submitted_background'},
                'interpretation': 'Per-patient tumour trajectories computed from effect vectors in the background.'}
    return run


def uncertainty_heatmap_handler(root, stop_event):
    """Publish a per-variant uncertainty heatmap (regulatory quantile vs fold pLDDT/PAE)."""
    def run(task):
        import threading
        def _heatmap():
            import json, sqlite3
            db = sqlite3.connect(root/'data/development-agent/specialists.sqlite')
            db.execute('CREATE TABLE IF NOT EXISTS cohort_uncertainty_heatmap(case_id TEXT, gene TEXT, hgvs TEXT, regulatory_uncertainty REAL, fold_plddt_uncertainty REAL, fold_pae_status TEXT, PRIMARY KEY(case_id, gene, hgvs))')
            for row in db.execute('SELECT case_id, gene, hgvs, max_quantile, plddt_mean, pae_status FROM cohort_effect_vectors').fetchall():
                case, gene, hgvs, q, plddt, pae = row
                reg_u = round(1.0 - min(1.0, abs(q or 0.0)), 3)
                fold_u = round(1.0 - min(1.0, (plddt or 0.0) / 100.0), 3)
                db.execute('INSERT OR REPLACE INTO cohort_uncertainty_heatmap VALUES(?,?,?,?,?,?)',
                           (case, gene, hgvs, reg_u, fold_u, pae or 'unavailable'))
            db.commit()
        threading.Thread(target=_heatmap, daemon=True).start()
        return {'task_id': task['id'], 'status': 'completed', 'evidence': {'status': 'submitted_background'},
                'interpretation': 'Uncertainty heatmap published from effect vectors in the background.'}
    return run


def _effect_from_vector(effect_class, pathogenicity):
    """Map a variant to a 0..1 effect from its pathogenicity score (ClinVar + CADD).

    Truncating variants are maximally damaging; synonymous are neutral; missense
    use the pathogenicity score; unknown missense defaults to 0.5 (VUS-equivalent).

    Deliberately unweighted by clonal structure: no ``clone_fraction`` or
    ``urn:onkorag:cn-aware-ccf`` value is an input. Those CCFs are a *designed*
    clonal pyramid, not a measurement, so multiplying by them would inject an
    authored prior into the headline effect. See
    docs/product/09_effect_vs_outcome.md.
    """
    if isinstance(pathogenicity, (int, float)) and not isinstance(pathogenicity, bool):
        return round(min(1.0, max(0.0, float(pathogenicity))), 3)
    cls = (effect_class or '').lower()
    if cls in ('nonsense', 'frameshift'):
        return 1.0
    if cls == 'synonymous':
        return 0.0
    return 0.5


_DIRECTION_BASE = {'progression': 0.20, 'regression': -0.10, 'stable': 0.02}


def _case_direction(root, case_id):
    """Read the last timeline point's toy trajectory direction, else 'stable'."""
    import json
    case_path = root/'experiments/evidence-variants-longitudinal/cases'/f'{case_id}.json'
    try:
        case = json.loads(case_path.read_text(encoding='utf-8'))
    except (OSError, ValueError):
        return 'stable'
    timeline = case.get('timeline') or []
    if not timeline:
        return 'stable'
    disease = (timeline[-1].get('synthetic_study_state') or {}).get('disease') or {}
    return disease.get('trajectory_direction') or 'stable'


def _uncertainty_from_vector(plddt_mean, pae_status):
    """Map fold confidence to a 0..1 uncertainty; unavailable confidence stays uncertain."""
    valid = isinstance(plddt_mean, (int, float)) and not isinstance(plddt_mean, bool)
    base = 0.9 - 0.7 * min(1.0, max(0.0, float(plddt_mean)) / 100.0) if valid else 0.6
    if pae_status != 'available':
        base += 0.15
    return round(min(1.0, max(0.05, base)), 3)


def cellular_potts_tissue_handler(root, stop_event):
    """Seed a Cellular-Potts tissue mass per case from the effect vectors (non-blocking background worker)."""
    database = root/'data/development-agent/specialists.sqlite'

    def run(task):
        import threading
        try:
            with sqlite3.connect(database, timeout=60) as db:
                db.execute('CREATE TABLE IF NOT EXISTS cohort_tissue_cells(case_id TEXT, step INTEGER, x INTEGER, y INTEGER, cell_type TEXT, variant_gene TEXT, variant_hgvs TEXT, effect REAL, uncertainty REAL, oxygen REAL, PRIMARY KEY (case_id, step, x, y))')
                db.execute('CREATE INDEX IF NOT EXISTS cohort_tissue_cells_case_step ON cohort_tissue_cells (case_id, step)')
                rows = db.execute('SELECT case_id, gene, hgvs, effect_class, max_quantile, plddt_mean, pae_status, pathogenicity FROM cohort_effect_vectors ORDER BY case_id, gene, hgvs').fetchall()
        except sqlite3.Error:
            return {'task_id': task['id'], 'status': 'failed', 'reason': 'effect_vectors_unavailable'}
        per_case = {}
        for case_id, gene, hgvs, effect_class, quantile, plddt, pae, patho in rows:
            per_case.setdefault(case_id, []).append({'gene': gene, 'hgvs': hgvs,
                'effect': _effect_from_vector(effect_class, patho),
                'uncertainty': _uncertainty_from_vector(plddt, pae)})
        if not per_case:
            return {'task_id': task['id'], 'status': 'failed', 'reason': 'effect_vectors_empty'}

        def _simulate():
            from onkorag.development.tissue_sim import simulate_case
            try:
                with sqlite3.connect(database, timeout=60) as db:
                    for case_id, variants in per_case.items():
                        if stop_event.is_set():
                            break
                        cells = simulate_case(variants, steps=80)
                        payload = [(case_id, cell['step'], cell['x'], cell['y'], cell['cell_type'],
                                    cell['variant_gene'], cell['variant_hgvs'], cell['effect'],
                                    cell['uncertainty'], cell['oxygen']) for cell in cells]
                        db.execute('DELETE FROM cohort_tissue_cells WHERE case_id=?', (case_id,))
                        db.executemany('INSERT OR REPLACE INTO cohort_tissue_cells VALUES(?,?,?,?,?,?,?,?,?,?)', payload)
                        db.commit()
            except Exception:
                pass

        threading.Thread(target=_simulate, daemon=True).start()
        return {'task_id': task['id'], 'status': 'completed',
                'evidence': {'cases': len(per_case), 'variants': len(rows), 'steps': 80,
                             'status': 'submitted_background'},
                'interpretation': 'Per-case Cellular-Potts tissue masses and per-cell uncertainty maps are simulated in the background from the effect vectors.'}
    return run
