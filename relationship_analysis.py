"""Exploratory assessment of the eight ALLILUYA relationship families.

Enumerates all unordered combinations of 55 metric IDs of sizes 1-3.
Family assessments are exploratory numerical diagnostics, not proof of
categorical morphisms or independent empirical validation.
"""

import itertools
import json
import math
from collections import Counter, defaultdict

FAMILIES = [
    "derivational", "statistical", "normalization", "information_theoretic",
    "predictive", "divergence", "sequential", "higher_order_interaction"
]

# Explicit formula candidates. These are mathematical definitions, not
# discovered relationships. A result is labelled derivational only when the
# complete required input set is present in the candidate combination.
FORMULAS = {
    "M004": {"inputs": ["M002", "M003"], "formula": "M003 / M002"},
    "M010": {"inputs": ["M002", "M009"], "formula": "M009 / M002"},
    "M011": {"inputs": ["M002", "M043", "M044", "M045", "M046"], "formula": "(M043 + M044 + M045 + M046) / M002"},
    "M015": {"inputs": ["M014", "M002"], "formula": "M002 / M014"},
    "M027": {"inputs": ["M018", "M014"], "formula": "M018 / M014"},
}


def _corr(a, b):
    n = min(len(a), len(b))
    if n < 3: return None
    x, y = a[:n], b[:n]
    mx, my = sum(x)/n, sum(y)/n
    vx = sum((v-mx)**2 for v in x)
    vy = sum((v-my)**2 for v in y)
    if vx <= 1e-12 or vy <= 1e-12: return None
    return sum((x[i]-mx)*(y[i]-my) for i in range(n)) / math.sqrt(vx*vy)


def _quantize(values, bins=8):
    if not values: return []
    ordered = sorted(values)
    if ordered[0] == ordered[-1]: return [0] * len(values)
    cuts = [ordered[min(len(ordered)-1, int(i*len(ordered)/bins))] for i in range(1,bins)]
    return [sum(v > c for c in cuts) for v in values]


def _mutual_information(a, b):
    n = min(len(a),len(b))
    if n < 3: return None
    aa, bb = _quantize(a[:n]), _quantize(b[:n])
    joint=Counter(zip(aa,bb)); ca=Counter(aa); cb=Counter(bb)
    mi=0.0
    for (x,y),count in joint.items():
        p=count/n
        mi += p*math.log2((count*n)/(ca[x]*cb[y]))
    return mi


def _r2(target, predictors):
    # Small ordinary-least-squares fit with intercept, implemented using
    # normal equations. Singular designs return None rather than a fake score.
    try:
        import numpy as np
        n=min([len(target)]+[len(x) for x in predictors])
        if n < max(8, len(predictors)+3): return None
        y=np.asarray(target[:n],dtype=float)
        X=np.column_stack([np.ones(n)]+[np.asarray(x[:n],dtype=float) for x in predictors])
        beta=np.linalg.lstsq(X,y,rcond=None)[0]
        pred=X@beta
        denom=float(((y-y.mean())**2).sum())
        if denom <= 1e-12: return None
        return max(-1.0,min(1.0,1.0-float(((y-pred)**2).sum())/denom))
    except Exception:
        return None


def _zscore(x):
    if not x: return []
    m=sum(x)/len(x); sd=math.sqrt(sum((v-m)**2 for v in x)/len(x))
    return [(v-m)/sd for v in x] if sd > 1e-12 else [0.0]*len(x)


def run_relationship_analysis(registry, observations, output_jsonl):
    metric_ids=sorted(registry)
    by_metric_scale=defaultdict(dict)
    for obs in observations:
        mid,scale=obs.get("metric_id"),obs.get("scale")
        value=obs.get("value")
        if isinstance(value,(int,float)) and not isinstance(value,bool):
            by_metric_scale[mid].setdefault(scale,{})[obs.get("entity_id")]=float(value)

    summary={"candidate_combinations":0,"evaluated_combinations":0,
             "not_evaluable_combinations":0,"assessments_by_family":{f:Counter() for f in FAMILIES},
             "combination_counts":{"1":len(metric_ids),"2":math.comb(len(metric_ids),2),"3":math.comb(len(metric_ids),3)}}

    with open(output_jsonl,"w",encoding="utf-8") as out:
        for size in (1,2,3):
            for combo in itertools.combinations(metric_ids,size):
                summary["candidate_combinations"] += 1
                common_scales=set.intersection(*(set(by_metric_scale[mid]) for mid in combo)) if combo else set()
                chosen=None; vectors=None
                for scale in ("paragraph","sentence","chapter","group"):
                    if scale not in common_scales: continue
                    maps=[by_metric_scale[mid][scale] for mid in combo]
                    ids=sorted(set.intersection(*(set(m) for m in maps)))
                    if len(ids)>=8:
                        chosen=scale; vectors=[[m[i] for i in ids] for m in maps]; break
                record={"metric_ids":list(combo),"size":size,"scale":chosen,"families":{}}
                if vectors is None:
                    summary["not_evaluable_combinations"] += 1
                    for fam in FAMILIES:
                        record["families"][fam]={"status":"not_evaluable","reason":"No common numeric scale with at least eight aligned observations."}
                        summary["assessments_by_family"][fam]["not_evaluable"] += 1
                else:
                    summary["evaluated_combinations"] += 1
                    # Derivational: explicit formula inputs are present.
                    deriv=[]
                    for target in combo:
                        deps=set(registry.get(target,{}).get("dependencies",[]))
                        if deps and deps.issubset(set(combo)):
                            deriv.append(target)
                    record["families"]["derivational"]={"status":"candidate_detected" if deriv else "no_registered_dependency_candidate","targets":deriv}
                    summary["assessments_by_family"]["derivational"][record["families"]["derivational"]["status"]]+=1
                    pairs=[_corr(vectors[i],vectors[j]) for i in range(size) for j in range(i+1,size)]
                    valid_corr=[abs(x) for x in pairs if x is not None]
                    stat=max(valid_corr) if valid_corr else None
                    record["families"]["statistical"]={"status":"computed" if stat is not None else "insufficient_variation","max_abs_pearson_r":stat}
                    summary["assessments_by_family"]["statistical"][record["families"]["statistical"]["status"]]+=1
                    norm_targets=[target for target,spec in FORMULAS.items() if target in combo and set(spec["inputs"]).issubset(combo)]
                    record["families"]["normalization"]={"status":"candidate_detected" if norm_targets else "no_registered_normalization_formula","targets":norm_targets}
                    summary["assessments_by_family"]["normalization"][record["families"]["normalization"]["status"]]+=1
                    mis=[_mutual_information(vectors[i],vectors[j]) for i in range(size) for j in range(i+1,size)]
                    mi=max((x for x in mis if x is not None),default=None)
                    record["families"]["information_theoretic"]={"status":"computed" if mi is not None else "insufficient_data","max_mutual_information_bits":mi,"discretization_bins":8}
                    summary["assessments_by_family"]["information_theoretic"][record["families"]["information_theoretic"]["status"]]+=1
                    r2s=[]
                    for i in range(size):
                        pred=[vectors[j] for j in range(size) if j!=i]
                        score=_r2(vectors[i],pred) if pred else None
                        if score is not None:r2s.append(score)
                    predscore=max(r2s,default=None)
                    record["families"]["predictive"]={"status":"exploratory_in_sample_fit" if predscore is not None else "not_computed","max_in_sample_r2":predscore,"warning":"Not cross-validated; not evidence of out-of-sample prediction."}
                    summary["assessments_by_family"]["predictive"][record["families"]["predictive"]["status"]]+=1
                    divs=[]
                    for i in range(size):
                        for j in range(i+1,size):
                            a,b=_zscore(vectors[i]),_zscore(vectors[j])
                            divs.append(sum(abs(a[k]-b[k]) for k in range(len(a)))/len(a))
                    div=sum(divs)/len(divs) if divs else None
                    record["families"]["divergence"]={"status":"computed" if div is not None else "not_applicable","mean_pairwise_zscore_absolute_difference":div}
                    summary["assessments_by_family"]["divergence"][record["families"]["divergence"]["status"]]+=1
                    seq=[]
                    for i in range(size):
                        for j in range(i+1,size):
                            da=[vectors[i][k+1]-vectors[i][k] for k in range(len(vectors[i])-1)]
                            db=[vectors[j][k+1]-vectors[j][k] for k in range(len(vectors[j])-1)]
                            c=_corr(da,db)
                            if c is not None:seq.append(abs(c))
                    seqscore=max(seq,default=None)
                    record["families"]["sequential"]={"status":"computed" if seqscore is not None else "insufficient_variation","max_abs_first_difference_correlation":seqscore}
                    summary["assessments_by_family"]["sequential"][record["families"]["sequential"]["status"]]+=1
                    interaction=None
                    if size==3:
                        gains=[]
                        for target_index in range(3):
                            other_indices=[j for j in range(3) if j != target_index]
                            joint=_r2(vectors[target_index],[vectors[j] for j in other_indices])
                            singles=[_r2(vectors[target_index],[vectors[j]]) for j in other_indices]
                            singles=[x for x in singles if x is not None]
                            if joint is not None and singles:
                                gains.append(joint-max(singles))
                        if gains: interaction=sum(gains)/len(gains)
                    record["families"]["higher_order_interaction"]={"status":"computed" if interaction is not None else "requires_three_metrics_or_variation","mean_joint_r2_gain_over_best_single_across_targets":interaction}
                    summary["assessments_by_family"]["higher_order_interaction"][record["families"]["higher_order_interaction"]["status"]]+=1
                out.write(json.dumps(record,ensure_ascii=False,allow_nan=False)+"\n")
    summary["assessments_by_family"]={k:dict(v) for k,v in summary["assessments_by_family"].items()}
    summary["family_assessment_count"]=summary["candidate_combinations"]*len(FAMILIES)
    summary["methodological_note"]="Exploratory screening only. Correlation, mutual information, in-sample fit, or similarity does not establish a categorical morphism. Sequential tests use the selected scale's entity order. Independent validation remains outstanding."
    return summary
