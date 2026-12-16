import asyncio
import json
from collections import Counter
import pytest
from fastapi.testclient import TestClient
import main
import rag_m2 as rag
from eval import correct, select_questions

C={'source':'sample.pdf','page':4,'section':'Intro','text':'The scheme launched in 2020.'}

def test_rrf():
    assert rag.rrf([0,1,2],[1,2,3])[0]==1

def test_bm25():
    counters=[Counter(['village']),Counter(['drone','drone'])]
    assert rag.bm25('drone',counters,1.5,Counter({'village':1,'drone':1}))[0]==1

def test_forged_page_removed():
    raw=json.dumps({'found':True,'answer':'2020 [p.4] [p.99]','chunk_ids':[1,99]})
    result=rag.parse_answer(raw,[C]); assert result['found']
    assert '[p.99]' not in result['answer']
    assert result['citations']==[{'source':'sample.pdf','page':4,'quote':C['text']}]

def test_no_real_citation_abstains():
    result=rag.parse_answer(json.dumps({'found':True,'answer':'2020 [p.99]','chunk_ids':[1]}),[C]); assert result==rag.unknown()

def test_gate_skips_generation(monkeypatch):
    async def no(*args): pytest.fail('Gate should not call model')
    monkeypatch.setattr(rag,'routed',no)
    assert asyncio.run(rag.generate_answer('q',[C],-2,0))==rag.unknown()

def test_rewrite_history(monkeypatch):
    async def fake(messages,validator):
        assert 'What about its date?' in messages[1]['content']
        return validator('When was SVAMITVA launched?')
    monkeypatch.setattr(rag,'routed',fake)
    req=rag.AnswerRequest(question='What about its date?',history=[{'role':'user','content':'Tell me about SVAMITVA'}])
    assert asyncio.run(rag.rewrite(req.question,req.history))=='When was SVAMITVA launched?'

def test_answer_route_and_cache(monkeypatch):
    main.cache.clear(); calls=[]
    monkeypatch.setattr(rag,'load_store',lambda:([],None,None,None,None,'test'))
    monkeypatch.setattr(rag,'threshold',lambda:0)
    async def retrieve(question): calls.append(question); return [C],5,{}
    async def answer(question,chunks,score,gate): return rag.parse_answer(json.dumps({'found':True,'answer':'2020 [p.4]','chunk_ids':[1]}),chunks)
    monkeypatch.setattr(rag,'retrieve',retrieve); monkeypatch.setattr(rag,'generate_answer',answer)
    client=TestClient(main.app)
    for _ in range(2):
        r=client.post('/answer',json={'question':'When did it launch?','history':[]})
        assert r.status_code==200 and r.json()['citations'][0]['page']==4
        assert set(r.json())=={'answer','found','citations'}
    assert calls==['When did it launch?']
    main.cache.clear()

def test_golden_distribution():
    rows=json.loads((rag.ROOT/'golden.json').read_text(encoding='utf-8'))
    assert Counter(q['type'] for q in rows)=={'text':12,'table':6,'scan':6,'unanswerable':6}
    assert Counter(q['type'] for q in select_questions(rows,10))=={'text':4,'table':2,'scan':2,'unanswerable':2}
    assert correct(rows[0],{'found':True,'answer':'24 April 2020 [p.4]'})


def test_backend_adds_citations_from_chunk_ids():
    raw=json.dumps({'found':True,'answer':'2020','chunk_ids':[1]})
    result=rag.parse_answer(raw,[C])
    assert result['answer']=='2020 [p.4]'
    assert result['citations'][0]['quote']==C['text']


def test_string_chunk_id_is_supported():
    result=rag.parse_answer(json.dumps({'found':True,'answer':'2020','chunk_ids':['1']}),[C])
    assert result['answer']=='2020 [p.4]'


def test_invalid_chunk_ids_trigger_fallback():
    with pytest.raises(ValueError):
        rag.parse_answer(json.dumps({'found':True,'answer':'2020','chunk_ids':[99]}),[C])
