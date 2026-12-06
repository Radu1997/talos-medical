"""Care-plan content similarity: structured actions + ROUGE-L + real BERTScore."""
import math
import os
import re


def content(plan):
    if plan.get('resourceType') != 'CarePlan':
        raise ValueError('Expected a FHIR CarePlan')
    parts = [plan.get('description', '')]
    codes = set()
    for activity in plan.get('activity', []):
        detail = activity.get('detail', {})
        code = detail.get('code', {})
        parts.extend([code.get('text', ''), detail.get('description', '')])
        codes.update((c.get('system', ''), c['code']) for c in code.get('coding', []) if c.get('code'))
    # Exclude common boilerplate, disclaimers, source titles and identifiers.
    return '\n'.join(x.strip() for x in parts if isinstance(x, str) and x.strip()), codes


def rouge_l(candidate, reference):
    a, b = re.findall(r'\w+', candidate.lower()), re.findall(r'\w+', reference.lower())
    if not a or not b:
        return 0.0
    if len(a) > 4096 or len(b) > 4096:
        raise ValueError('Care-plan content exceeds the 4096-token ROUGE evaluation budget')
    row = [0] * (len(b) + 1)
    for token in a:
        previous = row[:]
        for j, other in enumerate(b, 1):
            row[j] = previous[j - 1] + 1 if token == other else max(previous[j], row[j - 1])
    return 2 * row[-1] / (len(a) + len(b))


class BertSimilarity:
    def __init__(self, model='distilbert-base-uncased'):
        try:
            from bert_score import BERTScorer
        except ImportError:
            raise RuntimeError('Install the training extra: pip install -e ".[training]". BERTScore is not replaced by a lexical proxy.') from None
        self.scorer = BERTScorer(model_type=model, lang='en', rescale_with_baseline=False, device=os.getenv('ONKORAG_SCORER_DEVICE','cpu'))
        self.identity = {'backend': 'bert-score', 'model': model, 'hash': self.scorer.hash}

    def __call__(self, a, b):
        tokenizer = self.scorer._tokenizer
        limit = getattr(self.scorer._model.config, 'max_position_embeddings', 512)
        lengths = [len(tokenizer.encode(x, truncation=False)) for x in (a, b)]
        _, _, f = self.scorer.score([a], [b])
        return float(f[0]), max(lengths) > limit


class PlanSimilarity:
    def __init__(self, semantic, threshold=.85, structural_floor=.9):
        if not 0 <= threshold <= 1 or not 0 <= structural_floor <= 1:
            raise ValueError('Similarity thresholds must lie in [0,1]')
        self.semantic, self.threshold, self.floor = semantic, threshold, structural_floor

    def compare(self, generated, reference):
        a, ac = content(generated)
        b, bc = content(reference)
        rouge = rouge_l(a, b)
        bert, truncated = self.semantic(a, b) if a and b else (0., False)
        if not math.isfinite(bert):
            raise ValueError('Non-finite BERTScore')
        structured = 2 * len(ac & bc) / (len(ac) + len(bc)) if ac and bc else 0.
        # BERTScore's unrescaled cosine score may be negative; bound only its reward contribution.
        reward = .2 * rouge + .4 * max(0., min(1., bert)) + .4 * structured
        return {'rouge_l_f1': rouge, 'bertscore_f1': bert, 'structured_action_f1': structured,
                'composite': reward, 'weights': {'rouge_l': .2, 'bertscore': .4, 'structured': .4},
                'close_enough': bool(a and b and reward >= self.threshold and structured >= self.floor and not truncated),
                'semantic_truncated': truncated, 'semantic_backend': self.semantic.identity,
                'note': 'Text/action similarity is not clinical correctness, entailment or safety validation.'}
