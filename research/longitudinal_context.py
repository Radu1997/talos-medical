"""Past-only clinical history with lossless factoring of repeated observations."""

from copy import deepcopy
from onkorag.research.toy_targets import clinical_input, compact_history


class LongitudinalContext:
    def __init__(self):
        self.parent = None
        self.history = None
        self.last_date = None
        self.events = []

    def add(self, row):
        parent = row['provenance'].get('parent_case_id', row['provenance']['case_id'])
        date = row.get('longitudinal_generation', {}).get('decision_date')
        if parent != self.parent:
            self.parent = parent
            self.history = {'conditions': [], 'longitudinal_observations': {}}
            self.last_date = None
            self.events = []
        if self.last_date and date and date < self.last_date:
            raise ValueError('Nonchronological patient input')
        self.last_date = date
        current = clinical_input(row['bundle'])
        for condition in current['conditions']:
            if condition not in self.history['conditions']:
                self.history['conditions'].append(condition)
        for name, items in current['longitudinal_observations'].items():
            saved = self.history['longitudinal_observations'].setdefault(name, [])
            for item in items:
                if item[0] and date and item[0][:10] > date[:10]:
                    raise ValueError('Future observation in therapy input')
                if item not in saved:
                    saved.append(item)
        for e in row['bundle']['entry']:
            r = e['resource']
            if r.get('resourceType') not in {'MedicationAdministration', 'MedicationStatement', 'Procedure'}:
                continue
            event = {
                k: r[k]
                for k in (
                    'resourceType',
                    'status',
                    'code',
                    'medicationCodeableConcept',
                    'effectiveDateTime',
                    'effectivePeriod',
                    'performedDateTime',
                    'performedPeriod',
                )
                if k in r
            }
            if event not in self.events:
                self.events.append(event)
        return {
            'through': date,
            'observations': compact_history(self.history),
            'documented_treatment_events': deepcopy(self.events),
            'interpretation': 'Past and current findings only. Undated values have unknown availability. Proposed CarePlans are not administered treatments. No observed treatment history is not proof of no prior treatment.',
        }
