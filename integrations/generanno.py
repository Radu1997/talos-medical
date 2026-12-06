"""Pinned GENERanno masked-SNV scoring. Drug context is not a model input."""
import re

MODEL = "GenerTeam/GENERanno-eukaryote-0.5b-base"
REVISION = "1f2d71462e07078391b0af4442c26ddce9f2287e"


def snv_window(reference, alternate, window_bases=256):
    if not 32 <= window_bases <= 8190:
        raise ValueError("window_bases outside supported range")
    if not reference or len(reference) != len(alternate) or not re.fullmatch('[ACGTN]+', reference + alternate):
        raise ValueError("Equal-length uppercase DNA sequences required")
    changes = [i for i, (a,b) in enumerate(zip(reference, alternate)) if a != b]
    if len(changes) != 1:
        raise ValueError("Exactly one SNV required; indels and haplotypes need a separate scoring method")
    pos = changes[0]
    if reference[pos] not in 'ACGT' or alternate[pos] not in 'ACGT':
        raise ValueError("Variant alleles must be A/C/G/T")
    start = max(0, min(pos-window_bases//2, len(reference)-window_bases))
    return reference[start:start+window_bases], pos-start, reference[pos], alternate[pos], start


class GenerannoScorer:
    def __init__(self, cache_dir, device='cpu', window_bases=256):
        import os
        import sys
        from pathlib import Path
        runtime = Path(cache_dir).resolve().parent/'generanno-runtime'
        if runtime.is_dir() and 'transformers' not in sys.modules:
            sys.path.insert(0, str(runtime))
        os.environ.setdefault('HF_HOME', str(Path(cache_dir).resolve()))
        os.environ.setdefault('HF_HUB_CACHE', str(Path(cache_dir).resolve()/'hub'))
        os.environ.setdefault('TRANSFORMERS_CACHE', str(Path(cache_dir).resolve()/'hub'))
        os.environ.setdefault('HF_MODULES_CACHE', str(Path(cache_dir).resolve()/'modules'))
        os.environ.setdefault('HF_XET_CACHE', str(Path(cache_dir).resolve()/'xet'))
        import torch
        import transformers
        if transformers.__version__ != '4.44.2':
            raise RuntimeError('GENERanno requires the isolated transformers==4.44.2 runtime. Start a fresh process with data/generanno-runtime first on PYTHONPATH.')
        from transformers import AutoTokenizer, AutoModelForMaskedLM
        self.torch = torch
        torch.set_num_threads(min(4, torch.get_num_threads()))
        self.device, self.window_bases = device, window_bases
        local = Path(cache_dir)/'snapshot'
        use_local = (local/'revision.txt').is_file() and (local/'revision.txt').read_text().strip()==REVISION
        source = str(local) if use_local else MODEL
        self.tokenizer = AutoTokenizer.from_pretrained(source, revision=REVISION,
            cache_dir=cache_dir, trust_remote_code=True)
        self.model = AutoModelForMaskedLM.from_pretrained(source, revision=REVISION,
            cache_dir=cache_dir, trust_remote_code=True, use_safetensors=True,
            torch_dtype=torch.float32 if device == 'cpu' else torch.float16,
            attn_implementation='eager').to(device).eval()

    def score(self, reference, alternate):
        sequence, pos, ref, alt, start = snv_window(reference, alternate, self.window_bases)
        # A single nucleotide is masked; the score cannot see the answer allele.
        text = '<s>' + sequence[:pos] + '<mask>' + sequence[pos+1:]
        inputs = self.tokenizer(text, add_special_tokens=False, return_tensors='pt')
        inputs = {k:v.to(self.device) for k,v in inputs.items() if k in {'input_ids','attention_mask'}}
        mask = (inputs['input_ids'][0] == self.tokenizer.mask_token_id).nonzero().flatten()
        if len(mask) != 1:
            raise ValueError('Tokenizer must emit exactly one mask')
        with self.torch.inference_mode():
            logits = self.model(**inputs).logits[0, mask.item()].float().log_softmax(-1)
        score = float(logits[self.tokenizer.convert_tokens_to_ids(alt)] - logits[self.tokenizer.convert_tokens_to_ids(ref)])
        return {'status':'scored', 'model':MODEL, 'revision':REVISION,
                'alt_minus_ref_log_probability':score, 'window_start_in_catalog_sequence':start,
                'window_bases':len(sequence), 'variant_offset_in_window':pos,
                'interpretation':'Sequence-context compatibility only; not drug sensitivity, dose, survival or clinical hypothesis validation.'}
