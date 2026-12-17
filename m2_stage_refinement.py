"""Targeted controlled RAG ablation; never modifies the existing index or report."""
import asyncio
import json
import time
from pathlib import Path

from dotenv import load_dotenv
from rag_m2 import retrieve, generate_answer, rewrite, threshold

ROOT = Path(__file__).resolve().parent

async def measured(fn):
    start = time.perf_counter()
    try:
        result = await fn()
        return {'result': result, 'seconds': round(time.perf_counter()-start, 3)}
    except Exception as exc:
        return {'error': type(exc).__name__, 'seconds': round(time.perf_counter()-start, 3)}

async def main():
    load_dotenv()
    golden = json.loads((ROOT/'golden.json').read_text(encoding='utf-8'))
    gate = threshold()
    output = {'scope': 'Targeted ablation on existing golden questions, not an independent evaluation', 'threshold': gate, 'gate': [], 'rewrite': []}
    for q in [x for x in golden if x['type']=='unanswerable']:
        try:
            chunks, score, _ = await retrieve(q['question'])
            # Same retrieved evidence and generation implementation in both variants.
            with_gate = await measured(lambda: generate_answer(q['question'], chunks, score, gate))
            without_gate = await measured(lambda: generate_answer(q['question'], chunks, score, None))
            row = {'id':q['id'], 'question':q['question'], 'score':score, 'gate_rejected': bool(score < gate), 'with_gate':with_gate, 'without_gate':without_gate}
        except Exception as exc:
            row = {'id':q['id'], 'error':type(exc).__name__}
        output['gate'].append(row)
        print('GATE', row['id'], 'rejected:',row.get('gate_rejected'), 'without gate:',row.get('without_gate',{}).get('result',{}).get('answer'), 'errors:',row.get('error') or row.get('without_gate',{}).get('error') or row.get('with_gate',{}).get('error'), flush=True)
        await asyncio.sleep(.5)
    q = next(x for x in golden if x.get('history'))
    for enabled in (False, True):
        async def test():
            question = await rewrite(q['question'], q['history']) if enabled else q['question']
            chunks, score, _ = await retrieve(question)
            answer = await generate_answer(question, chunks, score, gate)
            return {'search_question': question, 'score': score, 'expected_page_in_top5': any(c['page']==q['page'] for c in chunks), 'answer': answer}
        row = {'id':q['id'], 'rewrite_enabled':enabled, **await measured(test)}
        output['rewrite'].append(row)
        print('REWRITE',enabled, row.get('result',{}).get('search_question'), row.get('result',{}).get('answer',{}).get('answer'), 'error:',row.get('error'),flush=True)
        await asyncio.sleep(.5)
    out = ROOT/'refinement'/'stage_ablation.json'
    out.parent.mkdir(exist_ok=True)
    out.write_text(json.dumps(output,indent=2,ensure_ascii=False),encoding='utf-8')
    print('Saved',out.relative_to(ROOT),'; existing index and report unchanged.',flush=True)

if __name__ == '__main__':
    asyncio.run(main())
