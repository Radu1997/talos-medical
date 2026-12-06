"""Conservative gate for automatically applied, pure data-transformation modules.
Not a general Python sandbox. Generated code outside this subset is rejected.
"""
import ast
IMPORTS={'copy':{'deepcopy'},'datetime':{'date','datetime','timezone'},'math':None,'re':None,
         'hashlib':None,'json':None,'rdkit':{'Chem'},
         'onkorag.development.specialist_artifacts':{'assess_artifact'},
         'onkorag.development.supervisor':{'validate_supervisor_decision'},
         'onkorag.integrations.research_sequence_patch':{'build_sequence_field_patch'}}
BUILTINS={'isinstance','len','str','int','float','bool','dict','list','set','tuple','sorted','enumerate','any','all','min','max','sum','range','zip','abs','round','ValueError','TypeError'}
ATTRS={'get','items','keys','values','append','extend','add','setdefault','copy','strip','lower','casefold','upper','startswith','endswith','split','join','replace','isoformat','date','fromisoformat','isfinite','log10','sqrt','MolFromSmiles','MolFromSmarts','GetSubstructMatches','HasSubstructMatch','compile','match','fullmatch','search','year','month','day','utc','astimezone','total_seconds','dumps','encode','sha256','hexdigest','Random','seed','random','gauss','uniform','randrange','choice','randint','shuffle','sample'}
def check_source(source):
 tree=ast.parse(source)
 own={n.name for n in tree.body if isinstance(n,ast.FunctionDef)}
 imported=set()
 for n in ast.walk(tree):
  if isinstance(n,(ast.ClassDef,ast.AsyncFunctionDef,ast.Await,ast.With,ast.AsyncWith,ast.Global,ast.Nonlocal,ast.Lambda,ast.Delete,ast.Yield,ast.YieldFrom)):
   raise ValueError('Unsupported generated-code construct: '+type(n).__name__)
  if isinstance(n,ast.FunctionDef) and (n.decorator_list or n.name.startswith('__')):raise ValueError('Decorators and magic functions prohibited')
  if isinstance(n,ast.Import):
   for a in n.names:
    if a.name not in {'math','re','hashlib','json','random'} or a.asname:raise ValueError('Import not allowed')
    imported.add(a.name)
  if isinstance(n,ast.ImportFrom):
   if n.level or n.module not in IMPORTS or IMPORTS[n.module] is None:raise ValueError('Import not allowed')
   for a in n.names:
    if a.name not in IMPORTS[n.module] or a.asname:raise ValueError('Import not allowed')
    imported.add(a.name)
  if isinstance(n,ast.Attribute) and n.attr not in ATTRS:raise ValueError('Attribute not allowed: '+n.attr)
  if isinstance(n,ast.Name) and n.id.startswith('__'):raise ValueError('Magic names prohibited')
 for n in ast.walk(tree):
  if isinstance(n,ast.Call):
   if isinstance(n.func,ast.Name):
    if n.func.id not in BUILTINS|own|imported:raise ValueError('Call not allowed: '+n.func.id)
   elif not isinstance(n.func,ast.Attribute):raise ValueError('Indirect calls prohibited')
 return True
