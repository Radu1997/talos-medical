"""`onkorag demo` - end-to-end run on synthetic MII-shaped data."""

from __future__ import annotations

import argparse
import json
import os
import tempfile

import numpy as np

from onkorag.core.config import Config
from onkorag.conformal.monitor import CoverageEProcess
from onkorag.encoders.genomics import ActionabilityEncoder
from onkorag.model.features import Featurizer
from onkorag.reporting.models import to_fhir_careplan_draft
from onkorag.planning.pipeline import OncoPipeline, build_secondary_use_cases
from onkorag.privacy.audit import AuditLog
from onkorag.privacy.consent import ConsentGate
from onkorag.privacy.pseudonym import Pseudonymizer
from onkorag.rag.entailment import MockSupportScorer
from onkorag.rag.generator import RationaleGenerator
from onkorag.rag.retriever import BM25Retriever
import onkorag.data.fixtures as synth


def demo(cfg_path: str | None, n: int, seed: int) -> dict:
    cfg = Config.load(cfg_path)
    pseudo = Pseudonymizer(os.environ.get(cfg.privacy.pseudonym_key_env, "x" * 32 + "demo-key").encode())
    gate = ConsentGate(cfg.privacy.consent_system, cfg.privacy.consent_required_codes)
    cases = build_secondary_use_cases(synth.records(n, seed), gate, pseudo)
    rng = np.random.default_rng(seed)
    idx = rng.permutation(len(cases))
    # disjoint splits: train | calibrate sets | calibrate claims | test
    a, b, c_ = (int(f * len(cases)) for f in (0.45, 0.65, 0.8))
    train, cal, cal_claims, test = (
        [cases[i] for i in idx[s]] for s in (slice(0, a), slice(a, b), slice(b, c_), slice(c_, None))
    )

    rules = synth.rules()
    llm = synth.NoisyMockLLM(seed)
    gen = RationaleGenerator(BM25Retriever(synth.corpus()), llm, scorer=MockSupportScorer())
    audit = AuditLog(os.path.join(tempfile.gettempdir(), "onkorag_audit.jsonl"))
    pipe = (
        OncoPipeline(cfg, Featurizer([ActionabilityEncoder(rules)]), gen, rules, audit)
        .fit(train)
        .calibrate(cal)
    )

    # claim calibration: annotated (score, supported) per calibration case.
    # In reality 'supported' comes from clinician annotation; here we know which claims were injected.
    ann = []
    for c in cal_claims:
        labels, _, _ = pipe.predict_set(c)
        if not 0 < len(labels) <= cfg.conformal.max_set_size:
            continue  # same condition under which claims are generated at inference
        claims = gen.run(c, labels)
        if claims:
            ann.append((gen.scores(claims), np.array([cl.text not in synth.HALLUCINATIONS for cl in claims])))
    pipe.calibrate_claims(ann)

    mon = CoverageEProcess(alpha0=cfg.conformal.alpha_treatment + 0.03)
    covered, sizes, defer, entity_cov = [], [], 0, {}
    claims_kept = claims_bad_kept = reports_with_bad = 0
    reports = []
    for c in test:
        r = pipe.run(c)
        hit = c.board_label in r.prediction_set
        covered.append(hit)
        sizes.append(len(r.prediction_set))
        defer += r.status == "defer"
        entity_cov.setdefault(c.entity, []).append(hit)
        mon.update(not hit)
        claims_kept += len(r.claims)
        bad = sum(cl.text in synth.HALLUCINATIONS for cl in r.claims)
        claims_bad_kept += bad
        reports_with_bad += r.status == "suggest" and bad > 0
        reports.append(r)

    example = next((r for r in reports if r.status == "suggest" and r.claims), reports[0])
    return {
        "n_cases_with_consent": len(cases),
        "split_train_cal_calclaims_test": [len(train), len(cal), len(cal_claims), len(test)],
        "target_coverage": 1 - cfg.conformal.alpha_treatment,
        "empirical_coverage": round(float(np.mean(covered)), 3),
        "coverage_by_entity": {k: round(float(np.mean(v)), 3) for k, v in sorted(entity_cov.items())},
        "mean_set_size": round(float(np.mean(sizes)), 2),
        "deferred": defer,
        "claim_threshold_tau": round(pipe.claim_filter.tau, 3),
        "claims_kept": claims_kept,
        "unsupported_claims_kept": claims_bad_kept,
        "target_reports_fully_supported": 1 - cfg.conformal.alpha_claims,
        "empirical_reports_fully_supported": round(
            1 - reports_with_bad / max(1, sum(r.status == "suggest" for r in reports)), 3
        ),
        "monitor_e_value": round(mon.e_value, 3),
        "monitor_alarm": mon.alarm,
        "example_report": example.to_dict(),
        "example_fhir_draft": to_fhir_careplan_draft(example),
    }


def _eval_once(tr, ca, te, encoders, cfg, seed) -> dict:
    from onkorag.conformal.split import SplitConformal
    from onkorag.model.classifier import TreatmentClassifier

    feat = Featurizer(encoders).fit(tr)
    clf = TreatmentClassifier().fit(feat.transform(tr), [c.board_label for c in tr])
    cp = SplitConformal(
        cfg.conformal.alpha_treatment, cfg.conformal.score, cfg.conformal.mondrian_min_n, seed
    )
    groups = (lambda cs: [c.entity for c in cs]) if cfg.conformal.mondrian_by_entity else (lambda cs: None)
    cp.calibrate(clf.predict_proba(feat.transform(ca)), clf.index([c.board_label for c in ca]), groups(ca))
    P = clf.predict_proba(feat.transform(te))
    sets = cp.predict_sets(P, groups(te))
    hit = [c.board_label in {clf.classes_[j] for j in s} for c, s in zip(te, sets)]
    top1 = [clf.classes_[int(np.argmax(p))] == c.board_label for c, p in zip(te, P)]
    by_ent: dict[str, list] = {}
    for c, h, s in zip(te, hit, sets):
        by_ent.setdefault(c.entity, []).append((h, len(s)))
    return {
        "n_labels": len(clf.classes_),
        "target_coverage": 1 - cfg.conformal.alpha_treatment,
        "coverage": round(float(np.mean(hit)), 3),
        "mean_set_size": round(float(np.mean([len(s) for s in sets])), 2),
        "top1_accuracy": round(float(np.mean(top1)), 3),
        "by_entity": {
            k: {
                "n": len(v),
                "coverage": round(float(np.mean([h for h, _ in v])), 3),
                "mean_size": round(float(np.mean([z for _, z in v])), 2),
                "group_conditional": cp.threshold(k)[1],
            }
            for k, v in sorted(by_ent.items(), key=lambda kv: -len(kv[1]))
        },
    }


def eval_sets(
    corpus_dir: str,
    cfg_path: str | None,
    seed: int,
    qualities: tuple[str, ...],
    pathology: str | None = None,
    pca: int = 32,
    only_with_slides: bool = False,
) -> dict:
    """Conformal treatment-set evaluation on the public corpus (no RAG yet).

    With --pathology: same split, run twice (baseline vs. + slide-FM embeddings). The coverage
    guarantee holds for both; the comparison that matters is set size and top-1 accuracy."""
    from onkorag.encoders.precomputed import PrecomputedSlideEncoder, load_slide_embeddings
    from onkorag.public.corpus import load

    cfg = Config.load(cfg_path)
    cases = load(corpus_dir, qualities)
    emb = load_slide_embeddings(pathology) if pathology else None
    if emb is not None and only_with_slides:
        cases = [c for c in cases if c.pseudonym in emb]
    rng = np.random.default_rng(seed)
    idx = rng.permutation(len(cases))
    a, b = int(0.5 * len(cases)), int(0.75 * len(cases))
    tr, ca, te = ([cases[i] for i in idx[s]] for s in (slice(0, a), slice(a, b), slice(b, None)))
    out = {
        "n_cases": len(cases),
        "split": [len(tr), len(ca), len(te)],
        "baseline": _eval_once(tr, ca, te, [ActionabilityEncoder(synth.rules())], cfg, seed),
    }
    if emb is not None:
        out["n_cases_with_slide_embedding"] = sum(c.pseudonym in emb for c in cases)
        out["with_pathology_fm"] = _eval_once(
            tr, ca, te, [ActionabilityEncoder(synth.rules()), PrecomputedSlideEncoder(emb, pca)], cfg, seed
        )
    return out


def corpus_cmd(args) -> dict:
    from onkorag.public import cbioportal, gdc
    from onkorag.public.corpus import build
    from onkorag.public.proteomics import load_matrix

    raw = args.raw
    if args.action == "crawl":
        return gdc.crawl(gdc.GDCClient(), args.projects, raw, refresh=args.refresh)
    if args.action == "enrich-cbio":
        out = {}
        for study in sorted(
            {cbioportal.PANCAN_STUDIES[p] for p in args.projects if p in cbioportal.PANCAN_STUDIES}
        ):
            for pid, attrs in cbioportal.fetch_sample_attributes(study).items():
                out[pid] = cbioportal.to_biomarkers(attrs)
        os.makedirs(raw, exist_ok=True)
        with open(os.path.join(raw, "cbio_biomarkers.json"), "w") as f:
            json.dump(out, f)
        return {"patients_with_msi_tmb": len(out)}
    if args.action == "build":
        cbio_path = os.path.join(raw, "cbio_biomarkers.json")
        cbio = json.load(open(cbio_path)) if os.path.exists(cbio_path) else None
        prot = None
        if args.proteomics:
            idmap = None
            if args.id_map:
                import csv

                idmap = {r[0]: r[1] for r in csv.reader(open(args.id_map))}
            prot = load_matrix(args.proteomics, idmap)
        return build(raw, args.out, cbio, prot, args.window)
    if args.action == "eval":
        q = ("explicit", "nos") if args.include_nos else ("explicit",)
        return eval_sets(args.out, args.config, args.seed, q, args.pathology, args.pca, args.only_with_slides)
    raise SystemExit(f"unknown action {args.action}")


def main(argv=None):
    from onkorag.public.gdc import DEFAULT_PROJECTS

    ap = argparse.ArgumentParser(prog="onkorag")
    sub = ap.add_subparsers(dest="cmd", required=True)
    from onkorag.app.entrypoint import add_arguments, run_args

    add_arguments(sub.add_parser("plan", help="single-patient FHIR -> CarePlan FHIR/text and uncertainty"))
    chemo = sub.add_parser("chemotherapy", help="native research discovery or assay viability fitting")
    chemo.add_argument("task", choices=["run", "fit-viability"])
    chemo.add_argument("--input", required=True)
    chemo.add_argument("--out", required=True)
    chemo.add_argument("--config", default="config/local.toml")
    chemo.add_argument("--bundle", help="FHIR bundle for opt-in Ensembl/VEP mapping")
    chemo.add_argument("--careplan", help="FHIR CarePlan with medication requests")
    chemo.add_argument(
        "--allow-public-molecular-lookup",
        action="store_true",
        help="Permit transmission of gene, variant and medication details to public services",
    )
    rt = sub.add_parser(
        "radiotherapy", help="research planning and measured calibration analysis; no device control"
    )
    rt.add_argument("task", choices=["plan", "calibration", "dose-profile"])
    rt.add_argument("--input", required=True)
    rt.add_argument("--out", required=True)
    rt.add_argument("--config", default="config/local.toml")
    h = sub.add_parser(
        "hallucinations", help="Berman-inspired review and donor-level conformal factuality evaluation"
    )
    hs = h.add_subparsers(dest="action", required=True)
    hp = hs.add_parser("prepare", help="freeze RAG generations and export independent review forms")
    hp.add_argument("--dataset", default="data/synthetic")
    hp.add_argument("--config", default="config/local.toml")
    hp.add_argument("--pubmed", required=True, help="frozen PubMed XML export with titles and abstracts")
    hp.add_argument("--out", required=True)
    hp.add_argument("--max-cases", type=int, default=100, help="donors per claim-calibration/test partition")
    hp.add_argument("--repeats", type=int, default=1)
    hp.add_argument(
        "--total-cases", type=int, default=100, help="total donors across claim-calibration and test"
    )
    hp.add_argument(
        "--resume", action="store_true", help="continue an interrupted study with unchanged settings"
    )
    hp.add_argument("--clinician-queries", help="JSON mapping every selected case ID to a clinician query")
    hp.add_argument("--mock", action="store_true")
    he = hs.add_parser(
        "evaluate", help="calibrate on reviewed calibration donors and evaluate held-out donors"
    )
    he.add_argument("--study", required=True)
    he.add_argument("--review", required=True)
    he.add_argument("--out", required=True)
    he.add_argument("--alpha", type=float, default=0.1)
    s = sub.add_parser("synthetic", help="generate disjoint semi-synthetic bundles from the public corpus")
    s.add_argument("--corpus", default="data/corpus")
    s.add_argument("--out", default="data/synthetic")
    s.add_argument("--n", type=int, default=400)
    s.add_argument("--seed", type=int, default=42)
    x = sub.add_parser("experiment", help="bundle -> MTB CarePlan -> narrative + separate uncertainty")
    x.add_argument("--dataset", default="data/synthetic")
    x.add_argument("--out", default="data/experiments/run")
    x.add_argument("--config", default="config/local.toml")
    x.add_argument("--mock", action="store_true", help="offline; neither provider is contacted")
    x.add_argument("--evidence", help="optional curated guideline/evidence JSONL with source citations")
    x.add_argument("--max-cases", type=int, default=5)
    d = sub.add_parser("demo")
    d.add_argument("--config")
    d.add_argument("--n", type=int, default=2000)
    d.add_argument("--seed", type=int, default=0)
    d.add_argument("--full", action="store_true")
    c = sub.add_parser("corpus", help="public TCGA/CPTAC corpus")
    c.add_argument("action", choices=["crawl", "enrich-cbio", "build", "eval"])
    c.add_argument("--raw", default="data/raw")
    c.add_argument("--out", default="data/corpus")
    c.add_argument("--projects", nargs="+", default=DEFAULT_PROJECTS)
    c.add_argument("--refresh", action="store_true")
    c.add_argument("--window", type=int, default=180)
    c.add_argument("--proteomics")
    c.add_argument("--id-map")
    c.add_argument("--config")
    c.add_argument("--seed", type=int, default=0)
    c.add_argument("--include-nos", action="store_true")
    c.add_argument(
        "--pathology", help="pickle with precomputed slide embeddings (e.g. TCGA_TITAN_features.pkl)"
    )
    c.add_argument("--pca", type=int, default=32)
    c.add_argument("--only-with-slides", action="store_true")
    g = sub.add_parser("agent", help="recursive RAG agent: FHIR bundle -> treatment-plan draft")
    g.add_argument("--bundle", help="FHIR Bundle JSON; omit for the offline synthetic demo")
    g.add_argument("--config")
    g.add_argument("--mock", action="store_true", help="use the offline mock LLM")
    g.add_argument("--fhir", action="store_true", help="print the CarePlan draft instead of the plan")
    g.add_argument("--n", type=int, default=1600)
    g.add_argument("--seed", type=int, default=0)
    args = ap.parse_args(argv)
    if args.cmd == "plan":
        result = run_args(args)
        print(json.dumps(result, indent=2, ensure_ascii=False, allow_nan=False))
        return
    if args.cmd == "chemotherapy":
        from pathlib import Path
        from onkorag.workflows.chemotherapy import ChemoCare
        from onkorag.model.viability import fit_viability

        if Path(args.out).exists():
            raise ValueError("Output already exists; choose a new filename")
        data = json.loads(Path(args.input).read_text(encoding="utf-8"))
        if args.task == "fit-viability":
            if args.bundle or args.careplan or args.allow_public_molecular_lookup:
                raise ValueError("Molecular options only apply to run")
            result = fit_viability(data)
        elif args.bundle or args.careplan or args.allow_public_molecular_lookup:
            if not (args.bundle and args.careplan and args.allow_public_molecular_lookup):
                raise ValueError("Mapping requires --bundle, --careplan and --allow-public-molecular-lookup")
            bundle = json.loads(Path(args.bundle).read_text(encoding="utf-8"))
            careplan = json.loads(Path(args.careplan).read_text(encoding="utf-8"))
            result = ChemoCare(Config.load(args.config)).run_with_bundle(
                data, bundle, careplan, allow_public_lookup=True
            )
        else:
            result = ChemoCare(Config.load(args.config)).run(data)
        with Path(args.out).open("x", encoding="utf-8") as f:
            json.dump(result, f, indent=2, allow_nan=False)
        print(json.dumps({"output": args.out, "status": result.get("status", "research_model_fitted")}))
        return
    if args.cmd == "radiotherapy":
        from onkorag.workflows.radiotherapy import run_radiotherapy

        print(
            json.dumps(
                run_radiotherapy(Config.load(args.config), args.task, args.input, args.out),
                indent=2,
                allow_nan=False,
            )
        )
        return
    if args.cmd == "hallucinations":
        from onkorag.evaluation.hallucinations import prepare_study, evaluate_study

        if args.action == "prepare":
            result = prepare_study(
                args.dataset,
                args.out,
                args.config,
                args.pubmed,
                mock=args.mock,
                max_cases=args.max_cases,
                repeats=args.repeats,
                clinician_queries=args.clinician_queries,
                total_cases=args.total_cases,
                resume=args.resume,
            )
        else:
            result = evaluate_study(args.study, args.review, args.out, alpha=args.alpha)
        print(json.dumps(result, indent=2, ensure_ascii=False, allow_nan=False))
        return
    if args.cmd == "synthetic":
        from onkorag.data.synthetic import generate

        print(json.dumps(generate(args.corpus, args.out, args.n, args.seed), indent=2))
        return
    if args.cmd == "experiment":
        from onkorag.evaluation.experiment import run_experiment

        print(
            json.dumps(
                run_experiment(
                    args.dataset,
                    args.out,
                    args.config,
                    mock=args.mock,
                    evidence_path=args.evidence,
                    max_cases=args.max_cases,
                ),
                indent=2,
            )
        )
        return
    if args.cmd == "agent":
        from onkorag.agent.demo import agent_demo, build_agent
        from onkorag.agent.mock import MockAgentLLM

        if not args.bundle:
            out = agent_demo(args.config, args.n, seed=args.seed)
        else:
            cfg = Config.load(args.config)
            recs = [b for _, b, _ in synth.records(args.n, args.seed)]  # reference models: synthetic only
            agent, _ = build_agent(
                cfg, recs[: len(recs) // 2], recs[len(recs) // 2 :], MockAgentLLM() if args.mock else None
            )
            plan = agent.run(json.load(open(args.bundle)))
            out = plan.to_fhir() if args.fhir else plan.to_dict()
        print(json.dumps(out, indent=2, ensure_ascii=False))
        return
    if args.cmd == "demo":
        out = demo(args.config, args.n, args.seed)
        if not args.full:
            out.pop("example_fhir_draft")
    else:
        out = corpus_cmd(args)
    print(json.dumps(out, indent=2, ensure_ascii=False))


if __name__ == "__main__":
    main()
