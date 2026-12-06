"""Read-only preview of explicitly recorded reviewed abstraction descriptors."""
import json
import sqlite3


def preview_reviewed_scenarios(root):
    path=root/'data/development-agent/specialists.sqlite'
    empty={'status':'awaiting_reviewed_abstractions','scenarios':[],'unresolved':[],
           'external_requests':0,'folds_submitted':0,
           'interpretation':'No reviewed abstraction records available; original genomic evidence is unchanged.'}
    if not path.is_file():return empty
    with sqlite3.connect(path.as_uri()+'?mode=ro',uri=True) as db:
        if not db.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name='reviewed_variant_abstractions'").fetchone():return empty
        rows=db.execute('SELECT abstraction FROM reviewed_variant_abstractions ORDER BY id').fetchall()
    from onkorag.integrations.minimal_genomic_scenarios import plan_minimal_scenarios
    result=plan_minimal_scenarios([json.loads(body) for (body,) in rows])
    return {**result,'status':'preview_only'}
