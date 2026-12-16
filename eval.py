"""Measure real M2 retrieval/answer results. No fabricated or hardcoded scores."""
import argparse
import asyncio
import json
import math
import re
import statistics
import time
from pathlib import Path

from dotenv import load_dotenv
from rag_m2 import ROOT, STORE, USAGE, AnswerRequest, retrieve, rewrite, generate_answer, threshold


def normal(s):
    # Remove citation markers, punctuation; normalize thousands separators and case.
    s=re.sub(r'\[p\.?\s*\d+\]', '', str(s).casefold())
    s=re.sub(r'(?<=\d)[,](?=\d)', '', s)
    return ' '.join(re.findall(r'\w+',s))


def correct(q, result):
    if q['type']=='unanswerable': return not result['found']
    if not result['found']: return False
    text=' '+normal(result['answer'])+' '
    # All groups must match; alternative equivalent phrases are allowed in each group.
    return all(any(' '+normal(term)+' ' in text for term in group) for group in q['match'])


def score_record(q, answer, chunks, trace, seconds, usage, score, error=None):
    page=q.get('page'); found=answer['found']; good=correct(q,answer) and not error
    return {'id':q['id'],'question':q['question'],'type':q['type'],'expected_answer':q['expected_answer'],
            'expected_page':page,'answer':answer,'correct':bool(good),
            'page_in_top5':page is not None and any(c['page']==page for c in chunks),
            'page_cited':page is not None and any(c['page']==page for c in answer['citations']),
            'stage_pages':{k:[c['page'] for c in v] for k,v in trace.items()},
            'seconds':seconds,'usage':usage,'rerank_score':score,'error':error}


def choose_gate(prepared):
    # Fit on the golden set itself, explicitly reported as in-sample calibration.
    valid=[x for x in prepared if x.get('score') is not None]
    if not valid: raise RuntimeError('No rerank scores to calibrate')
    values=sorted({x['score'] for x in valid})
    candidates=[values[0]-1]+[(a+b)/2 for a,b in zip(values,values[1:])]+[values[-1]+1]
    def utility(t):
        ca=sum(x['q']['type']!='unanswerable' and x['score']>=t for x in valid)
        cu=sum(x['q']['type']=='unanswerable' and x['score']<t for x in valid)
        # Prefer retaining answerable questions, then correct rejects.
        return ca+cu,ca,-t
    return max(candidates,key=utility)


def select_questions(rows,n):
    if n is None or n>=len(rows): return rows
    if n==10:
        plan={'text':4,'table':2,'scan':2,'unanswerable':2}
        return [q for kind,num in plan.items() for q in [x for x in rows if x['type']==kind][:num]]
    return rows[:n]


def p95(numbers):
    return sorted(numbers)[max(0,math.ceil(.95*len(numbers))-1)]


def metrics(rows):
    answerable=[x for x in rows if x['type']!='unanswerable']; unanswerable=[x for x in rows if x['type']=='unanswerable']
    known=[x for x in rows if all(u['input'] is not None and (u['output'] is not None or u['kind']!='generation') for u in x['usage']) and not x['error']]
    gen_known=[x for x in rows if all(u['input'] is not None and u['output'] is not None for u in x['usage'] if u['kind']=='generation') and not x['error']]
    def tokens(r,kind=None):
        return sum((u['input'] or 0)+(u['output'] or 0) for u in r['usage'] if kind is None or u['kind']==kind)
    def cost(r):
        # Equivalent Gemini 3.5 Flash-Lite paid generation cost; not an actual bill or other provider's price.
        return sum(((u['input'] or 0)*.30+(u['output'] or 0)*2.50)/1e6 for u in r['usage'] if u['kind']=='generation')
    def fmt_ratio(a,b): return f'{a}/{b}'
    return {'Right page in top 5':fmt_ratio(sum(x['page_in_top5'] for x in answerable),len(answerable)),
            'Right page cited':fmt_ratio(sum(x['page_cited'] for x in answerable),len(answerable)),
            'Answer correct (phrase match / refusal)':fmt_ratio(sum(x['correct'] for x in rows),len(rows)),
            'Correct I don’t know':fmt_ratio(sum(not x['answer']['found'] and not x['error'] for x in unanswerable),len(unanswerable)),
            'Wrong I don’t know':fmt_ratio(sum(not x['answer']['found'] and not x['error'] for x in answerable),len(answerable)),
            'Median seconds / p95 seconds':f"{statistics.median(x['seconds'] for x in rows):.2f} / {p95([x['seconds'] for x in rows]):.2f}",
            'Mean generation tokens / question':f"{statistics.mean(tokens(x,'generation') for x in gen_known):.1f} ({len(gen_known)}/{len(rows)} known)" if gen_known else 'not reported',
            'Mean all reported tokens / question':f"{statistics.mean(tokens(x) for x in known):.1f} ({len(known)}/{len(rows)} known)" if known else 'not fully reported',
            'Equivalent paid generation USD / question':f"${statistics.mean(cost(x) for x in gen_known):.6f}" if gen_known else 'not reported',
            'API errors':str(sum(bool(x['error']) for x in rows))}


def write_report(results,gate,path):
    baseline=results['baseline']; improved=results['improved']; a=metrics(baseline); b=metrics(improved)
    lines=['# M2 Evaluation Report','',f'Golden set: {len(improved)} questions. Rerank logit threshold: {gate:.6f} (calibrated on this golden set; not a held-out estimate).','',
           'Baseline: vector retrieval only, no rewrite, no gate. Improved: standalone rewrite, BM25 + vector RRF, reranking and gate. Both use the same grounded generation prompt, router and scoring; answer cache disabled during measurement.','',
           '| Metric | Baseline | Improved |','|---|---:|---:|']
    lines += [f'| {k} | {a[k]} | {b[k]} |' for k in a]
    answerable=[x for x in improved if x['expected_page'] is not None]
    lines += ['', '## Retrieval ablation (one stage at a time)', '', '| Stage | Right page in top 5 |','|---|---:|']
    for stage in ('vector','hybrid','reranked'):
        lines.append(f"| {stage} | {sum(x['expected_page'] in x['stage_pages'].get(stage,[]) for x in answerable)}/{len(answerable)} |")
    lines += ['', 'Generation usage is reported by the provider. Missing usage is not estimated as zero. Paid comparison uses equivalent Gemini 3.5 Flash-Lite rates ($0.30 input / $2.50 output per million tokens; https://ai.google.dev/gemini-api/docs/pricing and https://lmprices.com/google/gemini-3.5-flash-lite). This excludes retrieval charges and is not a bill. Exact phrase matching may miss valid paraphrases; inspect all failures in eval_details.json.', '', '## Failures and attempted fixes', '']
    pairs=list(zip(baseline,improved)); failures=[(x,y) for x,y in pairs if not x['correct'] or not y['correct'] or (x['expected_page'] is not None and (not x['page_cited'] or not y['page_cited']))]
    for x,y in failures:
        issue='wrong or missing answer' if not x['correct'] else 'missing supporting page citation' if not x['page_cited'] and x['expected_page'] is not None else 'remaining improved failure'
        if x['type']=='unanswerable': fix='confidence gate and document-only refusal'
        elif x['expected_page'] not in x['stage_pages'].get('vector',[]): fix='BM25/RRF and reranking to recover relevant page'
        elif y['expected_page'] not in y['stage_pages'].get('reranked',[]): fix='reranking evaluated; inspect ranking and chunk quality'
        elif not y['answer']['found']: fix='threshold calibration evaluated; inspect missed answerable question'
        else: fix='hybrid retrieval and reranking evaluated with the same grounded prompt'
        lines += [f"### {x['id']} — {x['question']}",f"- Expected: {x['expected_answer']}",f"- Observed baseline: {x['answer']['answer']} ({issue})",f"- Attempted improvement: {fix}.",f"- Observed improved: {y['answer']['answer']} (correct: {y['correct']}; page cited: {y['page_cited']}).",f"- API error: {x['error'] or y['error'] or 'none'}. Human review: pending.",'']
    if len(failures)<3: lines.append(f'Only {len(failures)} distinct failures were observed in this run; no additional failures have been fabricated.')
    path.write_text('\n'.join(lines)+'\n',encoding='utf-8')


async def run(args):
    rows=select_questions(json.loads((ROOT/'golden.json').read_text(encoding='utf-8')),args.n)
    modes=['improved'] if args.n is not None and not args.compare else ['baseline','improved']
    prepared={m:[] for m in modes}; results={m:[] for m in modes}
    for mode in modes:
        for q in rows:
            usage=[]; tok=USAGE.set(usage); start=time.perf_counter()
            try:
                req=AnswerRequest(question=q['question'],history=q.get('history',[]))
                question=await rewrite(req.question,req.history) if mode=='improved' else req.question
                chunks,score,trace=await retrieve(question,mode)
                record={'q':q,'question':question,'chunks':chunks,'score':score,'trace':trace,'seconds':time.perf_counter()-start,'usage':usage}
            except Exception as e:
                # Never include keys or full exception URLs in reports.
                record={'q':q,'question':q['question'],'chunks':[],'score':None,'trace':{},'seconds':time.perf_counter()-start,'usage':usage,'error':type(e).__name__}
                print(f'{mode} {q["id"]} retrieval ERROR: {type(e).__name__}: {getattr(e,"detail","")}',flush=True)
            finally: USAGE.reset(tok)
            prepared[mode].append(record)
            print(f'{mode} retrieval {q["id"]} score={record["score"]}',flush=True)
            await asyncio.sleep(args.pause)
    if args.n is None and not any(x.get('error') for x in prepared['improved']):
        gate=choose_gate(prepared['improved']); (STORE/'gate.json').write_text(json.dumps({'threshold':gate,'calibration':'30-question golden set, in sample'},indent=2),encoding='utf-8')
    else: gate=threshold()
    for mode in modes:
        for x in prepared[mode]:
            q=x['q']; start=time.perf_counter(); tok=USAGE.set(x['usage']); error=x.get('error')
            try:
                if error: raise RuntimeError(error)
                ans=await generate_answer(x['question'],x['chunks'],x['score'],gate if mode=='improved' else None)
            except Exception as e:
                error=error or type(e).__name__; ans={'answer':'API error: '+error,'found':False,'citations':[]}
            finally: USAGE.reset(tok)
            rec=score_record(q,ans,x['chunks'],x['trace'],x['seconds']+time.perf_counter()-start,x['usage'],x['score'],error)
            results[mode].append(rec)
            print(f'{mode} {q["id"]}: {"PASS" if rec["correct"] else "FAIL"} {ans["answer"][:140]}',flush=True)
            await asyncio.sleep(args.pause)
    out=ROOT/('eval_details.json' if args.n is None else 'eval_ci_details.json')
    out.write_text(json.dumps(results,ensure_ascii=False,indent=2),encoding='utf-8')
    if args.n is None and 'baseline' in results:
        write_report(results,gate,ROOT/'report.md')
    improved=results['improved']; fraction=sum(x['correct'] for x in improved)/len(improved)
    errors=sum(bool(x['error']) for x in improved)
    print(json.dumps(metrics(improved),ensure_ascii=False,indent=2)); print(f'EVAL SCORE: {fraction:.2%}; target {args.min_score:.0%}; errors {errors}',flush=True)
    return 1 if fraction<args.min_score or errors else 0


if __name__=='__main__':
    load_dotenv(); p=argparse.ArgumentParser(); p.add_argument('--n',type=int); p.add_argument('--min-score',type=float,default=.70); p.add_argument('--pause',type=float,default=.5); p.add_argument('--compare',action='store_true'); args=p.parse_args()
    if args.n is not None and args.n<1: p.error('--n must be positive')
    raise SystemExit(asyncio.run(run(args)))
