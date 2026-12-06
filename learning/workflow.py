"""Paired FHIR/CarePlan environment training with frozen, donor-disjoint calibration."""

from copy import deepcopy
from dataclasses import asdict
import json
import math
from pathlib import Path

import numpy as np

from onkorag.agent.core import RecursiveAgent, AgentBudget, strip_labels
from onkorag.agent.mock import MockAgentLLM
from onkorag.agent.plan import careplan_to_text
from onkorag.agent.tools import GuidelineSearch, ToolRegistry
from onkorag.app.entrypoint import validate_patient_bundle
from onkorag.conformal.claims import ConformalClaimFilter
from onkorag.encoders.huggingface import HuggingFaceTextEncoder
from onkorag.encoders.patient import build_patient_encoders
from onkorag.fhir.parser import parse_bundle
from onkorag.model.features import Featurizer
from onkorag.planning.pipeline import OncoPipeline
from onkorag.privacy.audit import AuditLog
from onkorag.privacy.egress import EgressPolicy
from onkorag.privacy.pseudonym import Pseudonymizer
from onkorag.rag.entailment import NLIScorer, MockSupportScorer
from onkorag.rag.generator import RationaleGenerator
from onkorag.rag.llm import MockLLM, OpenAICompatibleLLM
from onkorag.rag.retriever import HybridRetriever
from onkorag.rag.evidence import retrieval_report
from .environment import AgentEnvironment, EnvironmentRetriever
from .metrics import digest, hallucination_report, labels
from .similarity import content

SPLITS = {'train', 'calibration', 'claim_calibration', 'test'}
THERAPIES = {'OP', 'ST', 'CH', 'IM', 'ZS', 'HO', 'SZ', 'AS', 'WW', 'BS', 'SO'}


def patient_input(bundle):
    clean = strip_labels(deepcopy(bundle))
    clean['entry'] = [
        e for e in clean.get('entry', []) if e.get('resource', {}).get('resourceType') != 'CarePlan'
    ]
    return clean


def load_pairs(path):
    path = Path(path)
    if not path.is_file():
        raise FileNotFoundError(
            f'Paired dataset not found: {path.resolve()}. Supply a curated pairs.json or create '
            'test fixtures with: python -m onkorag.data.paired_fixtures --out data/paired-careplans'
        )
    manifest = json.loads(path.read_text(encoding='utf-8'))
    rows, ids, donors, bundle_splits = [], set(), {}, {}
    for source in manifest['pairs']:
        row = dict(source)
        synthetic = manifest.get('dataset_kind') == 'synthetic_test_only'
        expected_kind = (
            'synthetic_careplan'
            if synthetic
            else 'received_treatment'
            if manifest.get('dataset_kind') == 'received_treatment_proxy'
            else 'mtb_careplan'
        )
        if row.get('split') not in SPLITS or row.get('reference_kind') != expected_kind:
            raise ValueError(
                'Pairs require a valid split and reference_kind matching the declared dataset_kind'
            )
        if not isinstance(row.get('id'), str) or not row['id'] or row['id'] in ids:
            raise ValueError('Pair IDs must be unique nonempty strings')
        if not isinstance(row.get('donor_id'), str) or not row['donor_id']:
            raise ValueError('Original source donor identity is required')
        donor = row['donor_id']
        if donor in donors and donors[donor] != row['split']:
            raise ValueError('Donor leakage between partitions')
        donors[donor] = row['split']
        ids.add(row['id'])
        row['bundle'] = json.loads((path.parent / row['bundle']).read_text(encoding='utf-8'))
        row['reference'] = json.loads((path.parent / row['reference_careplan']).read_text(encoding='utf-8'))
        pid = validate_patient_bundle(row['bundle'])
        if digest(row['bundle']) != row.get('input_sha256'):
            raise ValueError('Ground-truth pair does not match the exact FHIR Bundle hash')
        # A patient cannot be moved across folds by relabelling the donor field.
        for identity in ('patient:' + pid, 'bundle:' + row['input_sha256']):
            if identity in bundle_splits and bundle_splits[identity] != row['split']:
                raise ValueError('Patient/bundle leakage between partitions')
            bundle_splits[identity] = row['split']
        subject = row['reference'].get('subject', {}).get('reference')
        if subject and subject != 'Patient/' + pid:
            raise ValueError('Reference CarePlan subject must match the paired patient')
        text, actions = content(row['reference'])
        codes = {code for system, code in actions if system == 'urn:onkorag:obds-therapieart'}
        if not text or not codes or not codes <= THERAPIES:
            raise ValueError(
                'Reference needs narrative and explicit oBDS therapy coding; never infer reference modalities from prose'
            )
        row['label'] = '+'.join(sorted(codes))
        row['donor_hash'] = digest(donor)
        row['synthetic_test_only'] = synthetic
        row['dataset_kind'] = manifest.get('dataset_kind', 'paired_mtb')
        rows.append(row)
    if set(r['split'] for r in rows) != SPLITS:
        raise ValueError('All four donor-disjoint partitions are required')
    return rows


def clean_config(value):
    if isinstance(value, dict):
        return {k: clean_config(v) for k, v in value.items() if k not in {'api_key', 'api_token'}}
    if isinstance(value, list):
        return [clean_config(v) for v in value]
    return value


class CarePlanWorkflow:
    def __init__(self, cfg, pairs, chunks, audit_path, *, mock=False, llm=None, retrieval_embedder=None):
        if any(r.get('synthetic_test_only') for r in pairs) and not mock:
            raise ValueError(
                'Synthetic reference plans are test fixtures: run with --mock, not as clinical ground truth'
            )
        if not chunks or len({c.id for c in chunks}) != len(chunks):
            raise ValueError('Separate literature corpus with unique evidence IDs is required')
        self.cfg, self.pairs, self.mock = cfg, pairs, mock
        pseudo = (
            Pseudonymizer(b'onkorag-paired-workflow-offline-fixtures')
            if mock
            else Pseudonymizer.from_env(cfg.privacy.pseudonym_key_env)
        )
        egress = EgressPolicy(cfg.privacy.egress_allowlist)
        encoders = [] if mock else build_patient_encoders(cfg, egress, case_key=pseudo)
        text_encoder = None
        if not mock and cfg.huggingface.enabled:
            text_encoder = HuggingFaceTextEncoder(cfg.huggingface, egress)
            encoders.append(text_encoder)
        self.cases = {}
        for row in pairs:
            pid = validate_patient_bundle(row['bundle'])
            case = parse_bundle(patient_input(row['bundle']), pseudo(pid))
            case.board_label = row['label']
            self.cases[row['id']] = case
        train = [r for r in pairs if r['split'] == 'train']
        self.feat = Featurizer(encoders).fit([self.cases[r['id']] for r in train])
        X = self.feat.transform([self.cases[r['id']] for r in train])
        self.env = AgentEnvironment(X, [r['label'] for r in train])
        if any(r['label'] not in self.env.classes_ for r in pairs):
            raise ValueError(
                'Held-out reference treatment outside the trained label space; coverage cannot be established'
            )
        if retrieval_embedder is None and text_encoder is not None:
            retrieval_embedder = lambda texts: np.stack([text_encoder.encode_text(text) for text in texts])
        retriever = HybridRetriever(chunks, embed=retrieval_embedder)
        audit_path = Path(audit_path)
        audit_path.parent.mkdir(parents=True, exist_ok=True)
        pipe = OncoPipeline(
            cfg,
            self.feat,
            RationaleGenerator(
                retriever, MockLLM(), scorer=MockSupportScorer() if mock else NLIScorer(cfg.claim_scorer)
            ),
            [],
            AuditLog(audit_path),
        )
        pipe.clf = self.env
        if llm is None:
            if not mock and not cfg.llm.token():
                raise ValueError('Configure [llm] credentials for live care-plan generation')
            llm = (
                MockAgentLLM()
                if mock
                else OpenAICompatibleLLM(
                    cfg.llm.base_url,
                    cfg.llm.model,
                    egress,
                    cfg.llm.temperature,
                    cfg.llm.timeout,
                    cfg.llm.token(),
                    min_interval_seconds=cfg.llm.min_interval_seconds,
                    max_tokens=cfg.llm.max_tokens,
                    chat_template_kwargs=cfg.llm.chat_template_kwargs,
                )
            )
        public_guidance = GuidelineSearch.from_jsonl(retriever, cfg.research.public_evidence_file)
        self.agent = RecursiveAgent(
            pipe,
            ToolRegistry([public_guidance]),
            llm,
            pseudo,
            AgentBudget(compact_prompts=True),
            extractive_only=False,
        )
        self.agent.prefetch = EnvironmentRetriever(chunks, self.env, embed=retrieval_embedder)
        self.retriever = retriever
        self.agent.rt_care.offline = self.agent.chemo_care.offline = mock
        source = Path(__file__).parents[1]
        self.protocol = digest(
            {
                'config': clean_config(asdict(cfg)),
                'mock': mock,
                'pairs': [
                    {
                        k: r[k]
                        for k in (
                            'id',
                            'split',
                            'donor_hash',
                            'input_sha256',
                            'label',
                            'reference_kind',
                            'synthetic_test_only',
                            'dataset_kind',
                        )
                    }
                    | {'reference': digest(r['reference'])}
                    for r in pairs
                ],
                'literature': [asdict(c) for c in chunks],
                'training_vectors': X.tolist(),
                'source': {
                    str(p.relative_to(source)): digest(p.read_text(encoding='utf-8'))
                    for p in sorted(source.rglob('*.py'))
                },
            }
        )
        self.artifact = None

    def train(
        self,
        metric,
        *,
        epochs=1,
        learning_rate=0.05,
        noise_std=0.01,
        max_episodes=100,
        retrieval_eval_queries=(),
    ):
        if self.env.frozen or epochs < 1 or max_episodes < 1 or not math.isfinite(noise_std) or noise_std < 0:
            raise ValueError('Invalid training settings or frozen environment')
        if not self.mock and metric.semantic.identity.get('backend') != 'bert-score':
            raise ValueError('Live training requires real BERTScore')
        pipe = self.agent.pipe
        original_predict = pipe.predict_set

        def training_prediction(case):
            p = self.env.predict_proba(self.feat.transform([case]))[0]
            # Training episodes are explicitly uncalibrated; freeze before held-out calibration.
            return [self.env.classes_[int(p.argmax())]], dict(zip(self.env.classes_, map(float, p))), False

        pipe.predict_set = training_prediction
        self.env.noise_std = noise_std
        history = []
        try:
            for _ in range(epochs):
                for row in self.pairs:
                    if row['split'] != 'train' or len(history) >= max_episodes:
                        continue
                    draft = self.agent.draft(patient_input(row['bundle']))
                    generated = {
                        'resourceType': 'CarePlan',
                        'activity': [
                            {
                                'detail': {
                                    'code': {
                                        'coding': [
                                            {'system': 'urn:onkorag:obds-therapieart', 'code': c}
                                            for c in o['therapy'].split('+')
                                        ],
                                        'text': o['therapy'],
                                    },
                                    'description': ' '.join(c['text'] for c in o['claims']),
                                }
                            }
                            for o in draft.options
                        ],
                    }
                    score = metric.compare(generated, row['reference'])
                    claims = draft.run.candidates
                    citation_gate = bool(claims) and all(
                        c['eligible']
                        and c['citation_schema_valid']
                        and c['citations']
                        and len(c['citations']) == len(c['proposed_citations'])
                        for c in claims
                    )
                    accepted = score['close_enough'] and citation_gate
                    score['close_enough'] = accepted
                    cited = {cid for c in claims for cid in c['citations']}
                    updated = self.env.update(
                        self.feat.transform([self.cases[row['id']]])[0],
                        row['label'],
                        score,
                        self.agent.prefetch.last_features,
                        cited,
                        learning_rate=learning_rate,
                        split=row['split'],
                    )
                    history.append(
                        {
                            'pair_id_hash': digest(row['id']),
                            'input_sha256': row['input_sha256'],
                            'similarity': score,
                            'citation_gate': citation_gate,
                            'updated': updated,
                        }
                    )
        finally:
            pipe.predict_set = original_predict
            self.env.noise_std = 0.0
        self.env.freeze()
        self._calibrate_treatment()
        retrieval_eval = (
            retrieval_report(self.retriever, retrieval_eval_queries)
            if retrieval_eval_queries
            else {
                'evaluated_queries': 0,
                'macro_average': {},
                'status': 'not_run_no_clinician_or_curator_labeled_relevant_evidence',
            }
        )
        self.artifact = {
            'schema': 'careplan-environment/v1',
            'protocol': self.protocol,
            'weights': self.env.state(),
            'history': history,
            'mock': self.mock,
            'retrieval': {
                'method': 'BM25+dense cosine (dense active only when an embedder is configured)',
                'metadata_filters': ['entity', 'histology', 'stage', 'biomarker', 'publication_date'],
                'evaluation': retrieval_eval,
            },
            'training': {
                'epochs': epochs,
                'learning_rate': learning_rate,
                'noise_std': noise_std,
                'similarity_threshold': metric.threshold,
                'structural_floor': metric.floor,
                'semantic_model': metric.semantic.identity,
            },
            'weight_scope': 'latent-distance and literature ranking; hosted LLM parameters unchanged',
        }
        return self.artifact

    def restore(self, artifact):
        if artifact['protocol'] != self.protocol or artifact['mock'] != self.mock:
            raise ValueError('Environment artifact does not match data, encoder, evidence, settings or code')
        self.env.restore(artifact['weights'])
        self.artifact = artifact
        self._calibrate_treatment()

    def _calibrate_treatment(self):
        rows = [r for r in self.pairs if r['split'] == 'calibration']
        # One fixed case per donor avoids treating correlated synthetic variants as exchangeable patients.
        rows = list({r['donor_hash']: r for r in rows}.values())
        self.agent.pipe.calibrate([self.cases[r['id']] for r in rows])

    def predict(self, bundle, *, row=None, source_donor_id=None):
        if not self.artifact or not self.env.frozen:
            raise ValueError('Train/freeze or restore an environment before inference')
        pid = validate_patient_bundle(bundle)
        fitted = [r for r in self.pairs if r['split'] in {'train', 'calibration', 'claim_calibration'}]
        if row is not None:
            if (
                row not in self.pairs
                or row['split'] not in {'claim_calibration', 'test'}
                or digest(bundle) != row['input_sha256']
            ):
                raise ValueError('Inference row/bundle must be in a held-out split')
        elif any(
            pid == validate_patient_bundle(r['bundle'])
            or (source_donor_id and source_donor_id == r['donor_id'])
            for r in fitted
        ):
            raise ValueError('Inference patient overlaps a fitted/calibration donor')
        plan = self.agent.run(patient_input(bundle))
        raw = plan.to_dict()
        raw['claim_threshold'] = plan.claim_threshold if math.isfinite(plan.claim_threshold) else None
        cp = plan.to_fhir()
        q, conditional = self.agent.pipe.cp.threshold(
            plan.entity if self.cfg.conformal.mondrian_by_entity else None
        )
        return {
            'environment_sha256': digest(self.artifact),
            'protocol': self.protocol,
            'dataset_kind': self.pairs[0]['dataset_kind'],
            'input_sha256': digest(bundle),
            'donor_hash': row['donor_hash'] if row else digest(source_donor_id or pid),
            'split': row['split'] if row else 'inference',
            'mock': self.mock,
            'careplan_fhir': cp,
            'careplan_text': careplan_to_text(cp),
            'plan': raw,
            'uncertainty': {
                'treatment': {
                    'prediction_set': plan.conformal_set,
                    'target_coverage': 1 - self.cfg.conformal.alpha_treatment,
                    'n_calibration': self.agent.pipe.cp.n_calibration,
                    'group_conditional': conditional,
                    'threshold': q if math.isfinite(q) else None,
                    'reference_target': (
                        'synthetic software-test target; not clinical ground truth'
                        if any(r.get('synthetic_test_only') for r in self.pairs)
                        else 'recorded received treatment modalities; not a recommendation or treatment benefit'
                        if self.pairs[0]['dataset_kind'] == 'received_treatment_proxy'
                        else 'paired MTB recommendation, not optimal treatment'
                    ),
                    'label_space': list(self.env.classes_),
                    'score': self.cfg.conformal.score,
                    'threshold_kind': 'finite' if math.isfinite(q) else 'positive_infinity',
                    'assumptions': 'Fixed model and exchangeable source donors; not a probability of treatment benefit.',
                },
                'hallucinations': hallucination_report(raw, self.agent.pipe.claim_filter),
            },
            'workflows': {'radiotherapy': plan.radiotherapy, 'chemotherapy': plan.chemotherapy},
        }

    def calibrate_claims(self, reviewed_results):
        grouped = {}
        expected = {
            r['input_sha256']: r['donor_hash'] for r in self.pairs if r['split'] == 'claim_calibration'
        }
        allowed = set(expected.values())
        seen = set()
        for result, review in reviewed_results:
            if (
                result['environment_sha256'] != digest(self.artifact)
                or result['split'] != 'claim_calibration'
                or result['donor_hash'] not in allowed
            ):
                raise ValueError('Claim calibration requires held-out results from this frozen environment')
            if expected.get(result['input_sha256']) != result['donor_hash']:
                raise ValueError('Claim calibration input does not match its manifest donor')
            if result['input_sha256'] in seen:
                raise ValueError('Duplicate claim calibration result')
            seen.add(result['input_sha256'])
            supported = labels(result, review)
            grouped.setdefault(result['donor_hash'], []).extend(
                zip([c['score'] for c in result['plan']['claim_candidates']], supported)
            )
        if set(grouped) != allowed or seen != set(expected):
            raise ValueError('Review every claim-calibration donor, including empty/deferred results')
        examples = [
            (np.array([x for x, _ in values]), np.array([y for _, y in values], dtype=bool))
            for values in grouped.values()
        ]
        self.agent.pipe.calibrate_claims(examples)
        filt = self.agent.pipe.claim_filter
        return {
            'environment_sha256': digest(self.artifact),
            'alpha': filt.alpha,
            'n': filt.n_calibration,
            'threshold': filt.tau if math.isfinite(filt.tau) else None,
            'threshold_kind': 'finite'
            if math.isfinite(filt.tau)
            else 'positive_infinity'
            if filt.tau > 0
            else 'negative_infinity',
            'review_sha256': digest(reviewed_results),
        }

    def restore_claims(self, calibration):
        if (
            calibration['environment_sha256'] != digest(self.artifact)
            or calibration['alpha'] != self.cfg.conformal.alpha_claims
        ):
            raise ValueError('Claim calibration invalid after environment/configuration changes')
        if calibration['n'] < 1 or calibration['threshold_kind'] not in {
            'finite',
            'positive_infinity',
            'negative_infinity',
        }:
            raise ValueError('Invalid claim calibration artifact')
        filt = self.agent.pipe.claim_filter
        filt.tau = (
            calibration['threshold']
            if calibration['threshold_kind'] == 'finite'
            else math.inf
            if calibration['threshold_kind'] == 'positive_infinity'
            else -math.inf
        )
        if calibration['threshold_kind'] == 'finite' and (
            type(filt.tau) not in (int, float) or not math.isfinite(filt.tau)
        ):
            raise ValueError('Invalid claim threshold')
        filt.n_calibration = calibration['n']
