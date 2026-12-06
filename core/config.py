"""Load and validate typed configuration for the research pipeline and its providers."""
from __future__ import annotations

import tomllib
import os
import warnings
from dataclasses import dataclass, field
from pathlib import Path


@dataclass
class ConformalCfg:
    alpha_treatment: float = 0.10
    alpha_claims: float = 0.10
    score: str = "aps"
    mondrian_by_entity: bool = True
    mondrian_min_n: int = 30
    max_set_size: int = 3

    def __post_init__(self):
        if not (0 < self.alpha_treatment < 1 and 0 < self.alpha_claims < 1):
            raise ValueError("Conformal alpha values must be strictly between 0 and 1")
        if self.score not in ("aps", "lac") or self.mondrian_min_n < 1 or self.max_set_size < 0:
            raise ValueError("Invalid conformal score, calibration group size or set size limit")


@dataclass
class DSFCfg:
    enabled: bool = False
    endpoint: str = ""
    api_token_env: str = "ONKORAG_DSF_TOKEN"
    timeout: float = 30.0

    def __post_init__(self):
        if self.timeout <= 0 or not self.api_token_env:
            raise ValueError("Invalid DSF endpoint configuration")


@dataclass
class StudyAPICfg:
    """Embedded, no-key SQLite study API plus optional loopback REST service."""
    enabled: bool = True
    database_path: str = "data/research/studies.sqlite3"
    host: str = "127.0.0.1"
    port: int = 8787

    def __post_init__(self):
        if self.host not in {"127.0.0.1", "localhost", "::1"} or not 1 <= self.port <= 65535:
            raise ValueError("Unauthenticated Study API must use a valid loopback host and port")


@dataclass
class HypothesisPolicyCfg:
    """REINFORCE policy over bounded hypothesis-prompt strategies (not LLM weights)."""
    enabled: bool = True
    learning_rate: float = 0.03
    baseline_rate: float = 0.1
    weights_file: str = ""

    def __post_init__(self):
        if not 0 < self.learning_rate <= 1 or not 0 < self.baseline_rate <= 1:
            raise ValueError("Invalid hypothesis policy-gradient settings")


@dataclass
class ResearchCfg:
    enabled: bool = False
    cohort_dataset: str = ""
    public_evidence_file: str = ""
    max_cohort_records: int = 5000
    max_hypotheses: int = 8
    min_cell_size: int = 5
    mii_torch_enabled: bool = True
    mii_torch_weights_file: str = ""
    hypothesis_policy: HypothesisPolicyCfg = field(default_factory=HypothesisPolicyCfg)
    study_api: StudyAPICfg = field(default_factory=StudyAPICfg)

    def __post_init__(self):
        if (self.max_cohort_records < 1 or self.max_hypotheses < 1 or
                self.min_cell_size < 1):
            raise ValueError("Invalid research workflow limits")


@dataclass
class ClaimScorerCfg:
    model: str = 'cross-encoder/nli-deberta-v3-small'
    revision: str = '9b04ba8f6b3dd4fdecba34bf349399f969b85ee5'
    max_tokens: int = 512
    local_files_only: bool = False

    def __post_init__(self):
        import re
        if not self.model or not re.fullmatch(r'[0-9a-f]{40}', self.revision):
            raise ValueError('Claim scorer requires a model and pinned 40-character commit revision')
        if type(self.max_tokens) is not int or self.max_tokens < 16:
            raise ValueError('Invalid NLI token limit')


@dataclass
class PrivacyCfg:
    egress_allowlist: list[str] = field(default_factory=lambda: ["localhost", "127.0.0.1"])
    consent_system: str = "urn:oid:2.16.840.1.113883.3.1937.777.24.5.3"
    consent_required_codes: list[str] = field(
        default_factory=lambda: ["2.16.840.1.113883.3.1937.777.24.5.3.8"]
    )
    pseudonym_key_env: str = "ONKORAG_PSEUDONYM_KEY"
    audit_log: str = "audit.jsonl"


@dataclass
class LLMCfg:
    base_url: str = "http://localhost:8000/v1"
    model: str = "local-model"
    temperature: float = 0.0
    api_key: str = field(default="", repr=False)
    api_key_env: str = "OPENAI_API_KEY"
    timeout: float = 120.0
    compact_prompts: bool = False
    min_interval_seconds: float = 0.0
    max_tokens: int = 2048
    chat_template_kwargs: dict[str, object] = field(default_factory=dict)

    def token(self) -> str:
        return os.environ.get(self.api_key_env) or self.api_key


@dataclass
class HuggingFaceCfg:
    enabled: bool = False
    model: str = "BAAI/bge-small-en-v1.5"
    endpoint: str = ""  # optional dedicated feature-extraction endpoint
    dimensions: int = 384
    api_token: str = field(default="", repr=False)
    api_token_env: str = "HF_TOKEN"
    timeout: float = 120.0

    def token(self) -> str:
        return os.environ.get(self.api_token_env) or self.api_token


@dataclass
class PatientEncoderCfg:
    """Upstream patient features; retains the deployed foundation/v1 wire contract."""
    enabled: bool = False
    endpoint: str = ""
    model: str = ""
    revision: str = ""
    preprocessing_version: str = ""
    dimensions: int = 0
    inputs_file: str = ""
    api_token: str = field(default="", repr=False)
    api_token_env: str = "HF_TOKEN"
    timeout: float = 120.0

    def token(self) -> str:
        return os.environ.get(self.api_token_env) or self.api_token


@dataclass
class RTServiceCfg:
    enabled: bool = False
    endpoint: str = ""
    model: str = ""
    revision: str = ""
    api_token: str = field(default="", repr=False)
    api_token_env: str = ""
    timeout: float = 120.0

    def token(self):
        return os.environ.get(self.api_token_env) or self.api_token


@dataclass
class RTCareCfg:
    inputs_file: str = ""
    dose_calibration_file: str = ""
    alpha_dose: float = 0.1


@dataclass
class ChemoCareCfg:
    inputs_file: str = ""
    calibration_file: str = ""
    alpha_response: float = 0.1
    max_candidates: int = 10

    def __post_init__(self):
        if not 0 < self.alpha_response < 1 or type(self.max_candidates) is not int or not 1 <= self.max_candidates <= 100:
            raise ValueError("Invalid chemotherapy alpha or candidate limit")


@dataclass
class ChemoNativeCfg:
    enabled: bool = False
    design_model: str = "genmol"
    settings_file: str = ""
    viability_model_file: str = ""


@dataclass
class QwenFineTuneCfg:
    base_model: str = "Qwen/Qwen3-4B-Instruct-2507"
    method: str = "qlora"
    output_dir: str = "models/qwen3-4b-mtb-lora"
    max_length: int = 8192
    epochs: float = 2.0
    learning_rate: float = 2e-4
    rank: int = 16
    reward_bert_model: str = "distilbert-base-uncased"

    def __post_init__(self):
        if (self.method != "qlora" or self.max_length < 512 or self.epochs <= 0 or
                self.learning_rate <= 0 or self.rank < 1 or not self.reward_bert_model.strip()):
            raise ValueError("Invalid Qwen fine-tuning settings")


@dataclass
class Config:
    claim_scorer: ClaimScorerCfg = field(default_factory=ClaimScorerCfg)
    conformal: ConformalCfg = field(default_factory=ConformalCfg)
    privacy: PrivacyCfg = field(default_factory=PrivacyCfg)
    llm: LLMCfg = field(default_factory=LLMCfg)
    huggingface: HuggingFaceCfg = field(default_factory=HuggingFaceCfg)
    patient_encoders: dict[str, PatientEncoderCfg] = field(default_factory=dict)
    radiotherapy: dict[str, RTServiceCfg] = field(default_factory=dict)
    rt_care: RTCareCfg = field(default_factory=RTCareCfg)
    chemotherapy: dict[str, RTServiceCfg] = field(default_factory=dict)
    chemo_care: ChemoCareCfg = field(default_factory=ChemoCareCfg)
    chemo_native: ChemoNativeCfg = field(default_factory=ChemoNativeCfg)
    qwen_finetune: QwenFineTuneCfg = field(default_factory=QwenFineTuneCfg)
    dsf: DSFCfg = field(default_factory=DSFCfg)
    research: ResearchCfg = field(default_factory=ResearchCfg)

    @property
    def foundation(self):
        """Deprecated Python alias, excluded from dataclass serialization."""
        warnings.warn("Config.foundation is deprecated; use patient_encoders", DeprecationWarning, stacklevel=2)
        return self.patient_encoders

    @foundation.setter
    def foundation(self, value):
        warnings.warn("Config.foundation is deprecated; use patient_encoders", DeprecationWarning, stacklevel=2)
        self.patient_encoders = value

    @classmethod
    def load(cls, path: str | Path | None = None) -> "Config":
        if path is None:
            return cls()
        raw = tomllib.loads(Path(path).read_text())
        if "foundation" in raw and "patient_encoders" in raw:
            raise ValueError("Use either [patient_encoders.*] or legacy [foundation.*], not both")
        if "foundation" in raw:
            warnings.warn("[foundation.*] is deprecated; rename it to [patient_encoders.*]",
                          FutureWarning, stacklevel=2)
        patient_encoders = {}
        for name, values in raw.get("patient_encoders", raw.get("foundation", {})).items():
            if name not in {"genomics", "protein", "radiology"}:
                raise ValueError(f"Unknown patient encoder modality: {name}")
            item = PatientEncoderCfg(**values)
            if item.inputs_file:
                item.inputs_file = str((Path(path).resolve().parent / item.inputs_file).resolve())
            patient_encoders[name] = item
        rt = raw.get("radiotherapy", {})
        if set(rt) - {"segmentation", "planning", "dose", "verification", "calibration"}:
            raise ValueError("Unknown radiotherapy service")
        rt_care = RTCareCfg(**raw.get("rt_care", {}))
        for key in ("inputs_file", "dose_calibration_file"):
            if getattr(rt_care, key):
                setattr(rt_care, key, str((Path(path).resolve().parent / getattr(rt_care, key)).resolve()))
        chemo = raw.get("chemotherapy", {})
        if set(chemo) - {"design", "response", "genmol", "molmim", "boltz2"}:
            raise ValueError("Unknown chemotherapy service")
        chemo_care = ChemoCareCfg(**raw.get("chemo_care", {}))
        native = ChemoNativeCfg(**raw.get("chemo_native", {}))
        qwen_finetune = QwenFineTuneCfg(**raw.get("qwen_finetune", {}))
        research_raw = raw.get("research", {})
        if "redcap" in research_raw:
            raise ValueError("[research.redcap] has been removed; configure [research.study_api]")
        research = ResearchCfg(**{**research_raw,
            "study_api": StudyAPICfg(**research_raw.get("study_api", {})),
            "hypothesis_policy": HypothesisPolicyCfg(**research_raw.get("hypothesis_policy", {}))})
        if research.study_api.database_path:
            research.study_api.database_path = str((Path(path).resolve().parent /
                research.study_api.database_path).resolve())
        if research.hypothesis_policy.weights_file:
            research.hypothesis_policy.weights_file = str(
                (Path(path).resolve().parent / research.hypothesis_policy.weights_file).resolve())
        if research.mii_torch_weights_file:
            research.mii_torch_weights_file = str(
                (Path(path).resolve().parent / research.mii_torch_weights_file).resolve())
        if research.cohort_dataset:
            research.cohort_dataset = str((Path(path).resolve().parent / research.cohort_dataset).resolve())
        if research.public_evidence_file:
            research.public_evidence_file = str((Path(path).resolve().parent / research.public_evidence_file).resolve())
        if native.design_model not in {"genmol", "molmim"}:
            raise ValueError("Select genmol or molmim for native design")
        for key in ("settings_file", "viability_model_file"):
            if getattr(native, key):
                setattr(native, key, str((Path(path).resolve().parent / getattr(native, key)).resolve()))
        if qwen_finetune.output_dir:
            qwen_finetune.output_dir = str((Path(path).resolve().parent / qwen_finetune.output_dir).resolve())
        for key in ("inputs_file", "calibration_file"):
            if getattr(chemo_care, key):
                setattr(chemo_care, key, str((Path(path).resolve().parent / getattr(chemo_care, key)).resolve()))
        return cls(
            claim_scorer=ClaimScorerCfg(**raw.get('claim_scorer', {})),
            conformal=ConformalCfg(**raw.get("conformal", {})),
            privacy=PrivacyCfg(**raw.get("privacy", {})),
            llm=LLMCfg(**raw.get("llm", {})),
            huggingface=HuggingFaceCfg(**raw.get("huggingface", {})),
            patient_encoders=patient_encoders,
            radiotherapy={k: RTServiceCfg(**v) for k, v in rt.items()},
            rt_care=rt_care,
            chemotherapy={k: RTServiceCfg(**v) for k, v in chemo.items()},
            chemo_care=chemo_care,
            chemo_native=native,
            qwen_finetune=qwen_finetune,
            dsf=DSFCfg(**raw.get("dsf", {})),
            research=research,
        )


# Compatibility for external imports. New code uses PatientEncoderCfg.
FoundationModelCfg = PatientEncoderCfg
