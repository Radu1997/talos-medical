"""Optional local wrappers for published single-cell embedding implementations.

Dependencies/checkpoints are supplied by the operator; no implicit installations.
"""

from onkorag.core.artifacts import file_sha256
import os
from pathlib import Path
import subprocess
import tempfile

import numpy as np


def validate_cells(data):
    if (
        not isinstance(data, dict)
        or set(data) != {"gene_ids", "values", "units"}
        or data["units"] != "counts"
    ):
        raise ValueError("Single-cell input requires raw counts and gene symbols")
    ids = data["gene_ids"]
    if (
        not isinstance(ids, list)
        or not ids
        or any(not isinstance(x, str) or not x for x in ids)
        or len(ids) != len(set(ids))
    ):
        raise ValueError("Unique gene symbols required")
    x = np.asarray(data["values"], dtype=float)
    if (
        x.ndim != 2
        or not len(x)
        or x.shape[1] != len(ids)
        or x.size > 10_000_000
        or not np.isfinite(x).all()
        or (x < 0).any()
        or not np.equal(x, np.floor(x)).all()
        or (x.sum(1) == 0).any()
    ):
        raise ValueError("Supply finite nonnegative cell-by-gene counts with nonempty cells")
    return x


def checked_artifacts(settings):
    artifacts = settings.get("artifacts", {})
    if not artifacts:
        raise ValueError("Pin local checkpoint and preprocessing assets with SHA-256 hashes")
    for path, expected in artifacts.items():
        actual = file_sha256(path)
        if actual != expected:
            raise ValueError("Local model artifact checksum mismatch")


def embed_omics(omics, settings):
    x = validate_cells(omics["single_cell_transcriptomics"])
    checked_artifacts(settings)
    name = settings["omics_model"]
    genes = omics["single_cell_transcriptomics"]["gene_ids"]
    if name == "scgpt":
        import anndata
        import torch
        from scgpt.tasks import embed_data

        torch.manual_seed(0)
        np.random.seed(0)
        adata = anndata.AnnData(x.astype(np.float32))
        adata.var_names = genes
        # Input counts are binned by scGPT's published embed_data implementation.
        result = embed_data(
            adata,
            settings["model_dir"],
            gene_col="index",
            obs_to_save=[],
            device=settings.get("device", "cuda"),
            use_fast_transformer=False,
        )
        embeddings = np.asarray(result.obsm["X_scGPT"])
    elif name in {"scfoundation", "uce"}:
        import pandas as pd

        repo = Path(settings["repository"]).resolve()
        # Temporary inference files stay under the explicitly configured project work directory.
        with tempfile.TemporaryDirectory(prefix="omics-", dir=settings["work_dir"]) as work:
            work = Path(work)
            python = settings["python"]
            if name == "scfoundation":
                model_dir = repo / "model"
                gene_order = pd.read_csv(model_dir / "OS_scRNA_gene_index.19264.tsv", sep="\t")[
                    "gene_name"
                ].tolist()
                if not set(genes) & set(gene_order):
                    raise ValueError("No genes match scFoundation vocabulary")
                frame = pd.DataFrame(x, columns=genes).reindex(columns=gene_order, fill_value=0)
                frame.to_csv(work / "counts.csv")
                command = [
                    python,
                    str(model_dir / "get_embedding.py"),
                    "--task_name",
                    "onkorag",
                    "--input_type",
                    "singlecell",
                    "--output_type",
                    "cell",
                    "--pool_type",
                    "all",
                    "--tgthighres",
                    "t4",
                    "--pre_normalized",
                    "F",
                    "--version",
                    "ce",
                    "--data_path",
                    str(work / "counts.csv"),
                    "--save_path",
                    str(work),
                ]
                cwd = model_dir
                output = work / "onkorag_01B-resolution_singlecell_cell_embedding_t4_resolution.npy"
            else:
                import anndata

                adata = anndata.AnnData(x.astype(np.float32))
                adata.var_names = genes
                adata.write_h5ad(work / "counts.h5ad")
                command = [
                    python,
                    str(repo / "eval_single_anndata.py"),
                    "--adata_path",
                    str(work / "counts.h5ad"),
                    "--dir",
                    str(work / "output") + os.sep,
                    "--species",
                    "human",
                    "--model_loc",
                    settings["model_path"],
                    "--batch_size",
                    "1",
                    "--nlayers",
                    str(settings["nlayers"]),
                ]
                cwd = repo
                output = work / "output" / "counts.h5ad"
            try:
                subprocess.run(
                    command,
                    cwd=cwd,
                    check=True,
                    timeout=settings.get("timeout", 1800),
                    stdout=subprocess.PIPE,
                    stderr=subprocess.PIPE,
                    creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
                )
            except (subprocess.SubprocessError, OSError):
                raise ValueError(
                    "Local omics inference failed; check installed runtime and pinned assets"
                ) from None
            if name == "scfoundation":
                embeddings = np.load(output, allow_pickle=False)
                if embeddings.ndim == 1 and len(x) == 1:
                    embeddings = embeddings[None, :]
            else:
                embeddings = np.asarray(anndata.read_h5ad(output).obsm["X_uce"])
    else:
        raise ValueError("Select scgpt, scfoundation or uce")
    if (
        embeddings.ndim != 2
        or embeddings.shape != (len(x), settings["embedding_dimensions"])
        or not np.isfinite(embeddings).all()
    ):
        raise ValueError("Omics model returned invalid dimensions or values")
    # Fixed mean pooling; do not mix patient/cell populations or silently switch aggregation.
    return embeddings.mean(axis=0).tolist()


def retrosynthesis(smiles, settings):
    import hashlib
    import importlib.metadata
    from pathlib import Path
    from aizynthfinder.aizynthfinder import AiZynthFinder

    finder = AiZynthFinder(configfile=settings["configfile"])
    # Keep the search within the enclosing local worker timeout.
    finder.config.search.time_limit = min(int(settings.get("search_time_seconds", 30)), 60)
    finder.config.search.iteration_limit = min(int(settings.get("search_iterations", 15)), 100)
    finder.stock.select(settings["stock"])
    finder.expansion_policy.select(settings["expansion_policy"])
    if settings.get("filter_policy"):
        finder.filter_policy.select(settings["filter_policy"])
    finder.target_smiles = smiles
    finder.tree_search()
    finder.build_routes()
    config = Path(settings['configfile'])
    try:
        version = importlib.metadata.version('aizynthfinder')
    except importlib.metadata.PackageNotFoundError:
        version = 'unknown'
    return {
        "status": "computational_routes",
        "statistics": finder.extract_statistics(),
        "routes": finder.routes.dicts,
        "experimentally_verified": False,
        "provenance": {
            "software": "AiZynthFinder",
            "version": version,
            "config_sha256": hashlib.sha256(config.read_bytes()).hexdigest() if config.is_file() else None,
            "stock": settings.get('stock'),
            "stock_version": "not established",
            "expansion_policy": settings.get('expansion_policy'),
            "filter_policy": settings.get('filter_policy'),
            "time_limit_seconds": min(int(settings.get('search_time_seconds', 30)), 60),
            "iteration_limit": min(int(settings.get('search_iterations', 15)), 100),
            "limitations": "Planner output only; reaction conditions, selectivity, precursor availability and laboratory success require independent verification.",
        },
    }
