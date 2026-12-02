import argparse, json, math
from pathlib import Path
from collections import defaultdict
from category_engine import FreeCategory, Generator, Cell, CellStore, FiniteMap, compare
from dataclasses import asdict

def build(bundle):
    registry = bundle['registry']['selected_metrics']
    run = bundle['run']
    cat, cells = FreeCategory(), CellStore()
    objects, evidence, diagnostics = {}, [], []
    def obj(id, **meta):
        if id not in objects:
            cat.add_object(id); cells.add(Cell(id,0)); objects[id] = meta
    series = defaultdict(dict)
    for i,row in enumerate(run['metric_observations']):
        mid, scale = row['metric_id'], row['scale']
        id = f'metric:{mid}:{scale}'
        obj(id, metric=mid, scale=scale, family=registry[mid]['family'])
        evidence.append({'id':f'intrinsic:{i}','object':id,'record':row})
        value = row['value']
        if type(value) in (int,float) and math.isfinite(value):
            key = str(row['entity_id'])
            if key in series[id]: raise ValueError(f'Duplicate observation {id}/{key}')
            series[id][key] = value
    for i,row in enumerate(run['relational_observations']):
        id = f"metric:{row['metric_id']}:{row['scale']}"
        obj(id,metric=row['metric_id'],scale=row['scale'],family=registry[row['metric_id']]['family'])
        evidence.append({'id':f'relational:{i}','object':id,'record':row})
    # Only explicitly implemented transformations become generators.
    for scale in ('sentence','paragraph','group','chapter'):
        ids = [f'metric:{m}:{scale}' for m in ('M002','M003','M004')]
        a,b,c = [series[id] for id in ids]
        keys = sorted(a.keys() & b.keys() & c.keys())
        if not keys: continue
        # Finite functions on aligned entity IDs, not a claim that the metric values determine every target.
        domain = frozenset(keys)
        observed = {k:c[k] for k in keys}
        predicted = {k:b[k]/a[k] if a[k] else 0.0 for k in keys}
        codomain = frozenset((*observed.values(),*predicted.values()))
        f = FiniteMap(domain,codomain,frozenset(predicted.items()))
        g = FiniteMap(domain,codomain,frozenset(observed.items()))
        src,tgt = f'aligned_entities:{scale}:TTR',f'finite_values:{scale}:TTR'
        obj(src,kind='finite_entity_set',values=keys)
        obj(tgt,kind='finite_value_set',values=sorted(codomain))
        for name, mapping in [('formula',predicted),('observed',observed)]:
            id=f'{name}:{scale}:TTR'
            cat.add_generator(Generator(id,src,tgt)); cells.add(Cell(id,1,src,tgt,'finite_function'))
            diagnostics.append({'generator':id,'mapping':mapping})
        result=compare(f,g)
        id=f'comparison:{scale}:TTR'
        diagnostics.append({'id':id,**result,'inputs':ids,'aligned_entities':keys})
        cells.add(Cell(id,2,f'formula:{scale}:TTR',f'observed:{scale}:TTR','empirical_comparison',(id,)))
    return {'schema_version':1,'formal_structure':'free_category_on_declared_generators','higher_structure':'globular_candidates_only','objects':objects,'generators':[asdict(g) for g in cat.generators.values()],'cells':[asdict(c) for c in cells.cells.values()],'evidence':evidence,'diagnostics':diagnostics,'unobserved_metrics':sorted(set(registry)-{m['metric'] for m in objects.values() if 'metric' in m})}

def main():
    p=argparse.ArgumentParser(); p.add_argument('--input',default='results/Research_Data.json'); p.add_argument('--output',default='results/categories/construction.json'); args=p.parse_args()
    result=build(json.loads(Path(args.input).read_text(encoding='utf-8')))
    out=Path(args.output); out.parent.mkdir(parents=True,exist_ok=True); out.write_text(json.dumps(result,indent=2,ensure_ascii=False,allow_nan=False),encoding='utf-8')
    print(f'{len(result["objects"])} objects; {len(result["generators"])} generators; {len(result["cells"])} cells. Output: {out}')
if __name__=='__main__': main()
