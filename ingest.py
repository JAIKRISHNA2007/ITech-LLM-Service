"""Parse selected public SVAMITVA pages on a laptop; never imports OCR on Render."""
import argparse
import asyncio
import base64
import json
import os
import re
from pathlib import Path
import httpx
import numpy as np
import fitz
import pdfplumber
from dotenv import load_dotenv
from rapidocr_onnxruntime import RapidOCR
from rag_m2 import ROOT, STORE, EMBED_MODEL, embed, chunk_text

SOURCE_URL='https://static.pib.gov.in/WriteReadData/specificdocs/documents/2023/may/doc202351190201.pdf'
SOURCE_NAME='SVAMITVA reform booklet (May 2023).pdf'
PAGES={4:('text','Introduction'),5:('text','Need for Reform'),9:('scan','CORS and Drones'),10:('text','DigiLocker and Dashboard'),11:('text','Coverage'),12:('text','Property Card Distribution'),14:('text','Benefits'),18:('table','Rural Land and Property: Before and After SVAMITVA'),20:('text','Expert Committee Report'),22:('text','National Meet')}


def clean(text):
    return re.sub(r'\s+',' ',text or '').strip()


def similarity(a,b):
    # Token multiset overlap; avoids penalising different reading order.
    from collections import Counter
    x=Counter(re.findall(r'\w+',a.casefold())); y=Counter(re.findall(r'\w+',b.casefold()))
    return 2*sum((x&y).values())/max(sum(x.values())+sum(y.values()),1)


def table_text(tables):
    out=[]
    for table in tables or []:
        rows=[' | '.join(clean(str(c or '')) for c in row) for row in table if any(c for c in row)]
        if len(rows)>=2: out.append('\n'.join(rows))
    return '\n\n'.join(out)


def table_quality(text):
    words=('objective','before','after','banks','money lenders','survey infrastructure','ground','disputes','title deeds','property tax','panchayat')
    return sum(w in clean(text).casefold() for w in words)


def split_words(text):
    words=text.split()
    return [' '.join(words[i:i+120]) for i in range(0,len(words),90) if i==0 or i+30<len(words)]


def vision(png):
    key=os.getenv('GEMINI_API_KEY')
    if not key: return '', 'Gemini key not configured'
    model=os.getenv('GEMINI_MODEL','gemini-3.5-flash-lite')
    try:
        r=httpx.post(f'https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent',headers={'x-goog-api-key':key},json={'contents':[{'parts':[{'text':'Transcribe all visible text on this document page accurately. Preserve numbers and units; do not add or infer anything. Return plain text only.'},{'inline_data':{'mime_type':'image/png','data':base64.b64encode(png).decode()}}]}]},timeout=60)
        r.raise_for_status()
        return ''.join(p.get('text','') for p in r.json()['candidates'][0]['content']['parts'] if not p.get('thought')), ''
    except Exception as exc:
        return '', f'Vision unavailable: {type(exc).__name__}'


async def main():
    load_dotenv()
    p=argparse.ArgumentParser(); p.add_argument('--pdf',type=Path,default=ROOT/'svamitva_source.pdf'); args=p.parse_args()
    if not args.pdf.exists():
        print('Downloading public SVAMITVA booklet...',flush=True)
        r=httpx.get(SOURCE_URL,follow_redirects=True,timeout=90,headers={'User-Agent':'Mozilla/5.0'})
        r.raise_for_status()
        if not r.content.startswith(b'%PDF'): raise RuntimeError('Download is not a PDF. Download source manually and use --pdf.')
        args.pdf.write_bytes(r.content)
    STORE.mkdir(exist_ok=True)
    chunks=[]; comparisons=[]; raw={}; ocr=RapidOCR()
    with fitz.open(args.pdf) as doc, pdfplumber.open(args.pdf) as pdf:
        if len(doc)<max(PAGES): raise ValueError('Unexpected source PDF')
        for page_no,(kind,section) in PAGES.items():
            page=doc[page_no-1]; pp=pdf.pages[page_no-1]
            plain=page.get_text(sort=True); secondary=pp.extract_text() or ''
            anchors={4:('central sector','pilot phase'),5:('agricultural land','lal dora'),9:('drone','cors'),10:('digilocker','property card'),11:('coverage','mou'),12:('763','property card'),14:('land governance','economic growth'),18:('before svamitva','after svamitva'),20:('expert committee','february 2022'),22:('national meet','officials')}
            combined=clean(plain+' '+secondary).casefold()
            if len(combined.split())>=20 and not all(a in combined for a in anchors[page_no]):
                raise RuntimeError(f'Page {page_no} does not match the expected public booklet. Check the PDF edition/page numbering.')
            if kind=='table':
                # Compare two independent table extraction engines, with text strategies for borderless tables.
                a=[]; b=[]
                for settings in ({},{'vertical_strategy':'text','horizontal_strategy':'text'}):
                    try: a.append(table_text([t.extract() for t in page.find_tables(**settings).tables]))
                    except Exception: pass
                    try: b.append(table_text(pp.extract_tables(table_settings=settings)))
                    except Exception: pass
                a=max(a or [''],key=lambda t:(table_quality(t),len(t)))
                b=max(b or [''],key=lambda t:(table_quality(t),len(t)))
                tool,text=max([('PyMuPDF find_tables',a),('pdfplumber',b)],key=lambda x:(table_quality(x[1]),len(x[1])))
                raw[str(page_no)]={'pymupdf_table':a,'pdfplumber_table':b,'plain_reference':plain}
                if table_quality(text)<7:
                    (STORE/'parser_outputs.json').write_text(json.dumps(raw,indent=2,ensure_ascii=False),encoding='utf-8')
                    raise RuntimeError('Table extraction incomplete. Review rag_data/parser_outputs.json; do not index incorrect table.')
                comparisons.append([page_no,'table','PyMuPDF find_tables',f'{len(a.split())} words; {table_quality(a)}/11 row/header markers', 'selected' if tool.startswith('PyMuPDF') else 'not selected'])
                comparisons.append([page_no,'table','pdfplumber',f'{len(b.split())} words; {table_quality(b)}/11 row/header markers','selected' if tool=='pdfplumber' else 'not selected'])
                parts=[text]
            elif kind=='scan' or len(plain.split())<20:
                # A reproducible image-only scan simulation of public page 9. The original text is used ONLY as comparison reference.
                pix=page.get_pixmap(matrix=fitz.Matrix(2.5,2.5),alpha=False)
                png=pix.tobytes('png')
                # Save a real image-only PDF locally, not a text-layer shortcut.
                scan=fitz.open(); dest=scan.new_page(width=page.rect.width,height=page.rect.height); dest.insert_image(dest.rect,stream=png)
                scan.save(ROOT/'svamitva_scan_sample.pdf'); scan.close()
                result,_=ocr(np.frombuffer(pix.samples,dtype=np.uint8).reshape(pix.height,pix.width,pix.n))
                a='\n'.join(row[1] for row in (result or [])); b,err=vision(png)
                ref=plain if len(plain.split())>=20 else secondary
                tool,text=max([('RapidOCR',a),('Gemini vision',b)],key=lambda x:similarity(x[1],ref) if ref.strip() else len(x[1]))
                raw[str(page_no)]={'ocr':a,'vision':b,'original_reference':ref,'selected':tool}
                for label,val,note in [('RapidOCR',a,''),('Gemini vision',b,err)]:
                    comparisons.append([page_no,'scan (rasterized)',label,f'{len(val.split())} words; reference overlap {similarity(val,ref):.2f}',note or ('selected; manual review required' if label==tool else 'not selected')])
                if len(text.split())<20: raise RuntimeError('OCR did not produce enough text')
                parts=split_words(clean(text))
            else:
                # Prefer lightweight PyMuPDF, but compare against pdfplumber and select the more complete output.
                tool,text=max([('PyMuPDF',plain),('pdfplumber',secondary)],key=lambda x:len(set(x[1].split())))
                raw[str(page_no)]={'pymupdf':plain,'pdfplumber':secondary,'selected':tool}
                for label,val in [('PyMuPDF',plain),('pdfplumber',secondary)]:
                    comparisons.append([page_no,'text',label,f'{len(val.split())} words; overlap {similarity(plain,secondary):.2f}','selected' if label==tool else 'not selected'])
                parts=split_words(clean(text))
            title=section
            detected_title=next((line.strip() for line in (text or '').splitlines() if line.strip()), '')
            review=sum(c.isalpha() for c in detected_title)<3 or detected_title.isdigit() or kind=='scan'
            for part in parts:
                chunks.append({'id':len(chunks)+1,'source':SOURCE_NAME,'section':title,'detected_title':detected_title,'page':page_no,'type':kind,'text':part,'needs_review':review})
            print(f'Page {page_no}: {kind}, {len(parts)} chunk(s), {tool}',flush=True)
    (STORE/'parser_outputs.json').write_text(json.dumps(raw,ensure_ascii=False,indent=2),encoding='utf-8')
    lines=['# Parser comparison (measured outputs)','',f'Source: {SOURCE_URL}', '', 'Page 9 is a deliberately rasterized scan simulation; OCR/vision outputs are available for manual review.','', '| Page | Type | Tool | Output | Notes |','|---:|---|---|---|---|']
    lines += ['| '+' | '.join(map(str,row))+' |' for row in comparisons]
    (STORE/'parser_comparison.md').write_text('\n'.join(lines)+'\n',encoding='utf-8')
    print(f'Embedding {len(chunks)} chunks using {EMBED_MODEL}...',flush=True)
    batches=[]
    for i in range(0,len(chunks),8):
        batches.append(await embed([chunk_text(c) for c in chunks[i:i+8]],'passage'))
    vectors=np.concatenate(batches)
    # Replace the previous index only after the entire new index is generated successfully.
    np.save(STORE/'vectors.tmp.npy',vectors)
    (STORE/'chunks.tmp.json').write_text(json.dumps({'embedding_model':EMBED_MODEL,'source_url':SOURCE_URL,'chunks':chunks},ensure_ascii=False,indent=2),encoding='utf-8')
    (STORE/'vectors.tmp.npy').replace(STORE/'vectors.npy'); (STORE/'chunks.tmp.json').replace(STORE/'chunks.json')
    (STORE/'gate.json').unlink(missing_ok=True)
    print(f'INDEX READY: {len(chunks)} chunks, vectors {vectors.shape}. Review parser_outputs.json, especially scan and table.',flush=True)

if __name__=='__main__': asyncio.run(main())
