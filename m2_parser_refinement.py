"""Standalone local parser experiment. Does not write to rag_data or alter M2 API."""
import argparse
import json
from pathlib import Path
from collections import Counter
import re
import fitz
import pdfplumber


def normalize(text):
    return ' '.join(str(text or '').split())


def agreement(a,b):
    x=Counter(re.findall(r'\w+',a.casefold())); y=Counter(re.findall(r'\w+',b.casefold()))
    return 2*sum((x&y).values())/max(sum(x.values())+sum(y.values()),1)


def table_candidates(tables):
    result=[]
    for rows in tables:
        rows=[[normalize(c) for c in row] for row in rows]
        # Reject decorative headers and single-column text boxes.
        if sum(sum(bool(c) for c in row)>=2 for row in rows)<3:
            continue
        result.append(rows)
    return result


def classify(page, pp):
    plain=page.get_text(sort=True)
    secondary=pp.extract_text() or ''
    # Use best available native text layer to detect image-dominant pages.
    if max(len(plain.split()),len(secondary.split()))<20:
        return 'scan',plain,secondary,[],[]
    a=table_candidates([t.extract() for t in page.find_tables().tables])
    b=table_candidates(pp.extract_tables() or [])
    return ('table' if a or b else 'text'),plain,secondary,a,b


def main():
    p=argparse.ArgumentParser(); p.add_argument('--pdf',default='svamitva_source.pdf'); p.add_argument('--pages',nargs='+',type=int,default=[4,5,6,9,10,11,12,14,18,20,22]); p.add_argument('--classify-only',action='store_true'); args=p.parse_args()
    if not args.classify_only:
        import numpy as np
        from rapidocr_onnxruntime import RapidOCR
        from ingest import vision
        from dotenv import load_dotenv
        load_dotenv(); ocr=RapidOCR()
    records=[]
    with fitz.open(args.pdf) as doc, pdfplumber.open(args.pdf) as pdf:
        for n in args.pages:
            page=doc[n-1]; kind,a,b,ta,tb=classify(page,pdf.pages[n-1]); rec={'page':n,'type':kind,'native_words':len(a.split()),'pdfplumber_words':len(b.split()),'table_candidates':{'pymupdf':len(ta),'pdfplumber':len(tb)}}
            print(f'Page {n}: {kind}; native words={len(a.split())}; tables={len(ta)}/{len(tb)}',flush=True)
            if args.classify_only:
                records.append(rec); continue
            if kind=='scan':
                pix=page.get_pixmap(matrix=fitz.Matrix(2.5,2.5),alpha=False)
                rows,_=ocr(np.frombuffer(pix.samples,dtype=np.uint8).reshape(pix.height,pix.width,pix.n))
                o='\n'.join(r[1] for r in (rows or [])); v,err=vision(pix.tobytes('png')); sim=agreement(o,v)
                # Conservative default: select OCR when tools disagree, flag human review.
                selected='Gemini Vision' if v.strip() and sim>=0.65 else 'RapidOCR'
                text=v if selected=='Gemini Vision' else o
                rec.update(ocr=o,vision=v,vision_error=err,agreement=sim,selected=selected,output=text,needs_review=True)
                print(f'  OCR={len(o.split())} words; Vision={len(v.split())} words; agreement={sim:.2f}; selected={selected}; vision_error={err or "none"}',flush=True)
                print('  OCR OUTPUT:',o,flush=True); print('  VISION OUTPUT:',v,flush=True)
            elif kind=='table':
                # Preserve each detected table intact; choose engine by populated cells, not by raw repeated word count.
                score=lambda tables: sum(bool(c) for t in tables for r in t for c in r)
                chosen=tb if score(tb)>=score(ta) else ta
                rec.update(pymupdf_tables=ta,pdfplumber_tables=tb,selected='pdfplumber' if chosen is tb else 'PyMuPDF',table_chunks=['\n'.join(' | '.join(r) for r in t) for t in chosen],needs_review=True)
                print(f'  Selected {rec["selected"]}; {len(chosen)} intact table(s)',flush=True)
            else:
                text=a if len(a.split())>=len(b.split()) else b
                title=next((x.strip() for x in text.splitlines() if x.strip()),'')
                rec.update(pymupdf=a,pdfplumber=b,selected='PyMuPDF' if text is a else 'pdfplumber',agreement=agreement(a,b),output=text,needs_review=sum(c.isalpha() for c in title)<3)
            records.append(rec)
    out=Path('refinement')/('classification.json' if args.classify_only else 'parser_comparison.json'); out.parent.mkdir(exist_ok=True); out.write_text(json.dumps(records,ensure_ascii=False,indent=2),encoding='utf-8'); print('Saved',out,'; production index unchanged.')


if __name__=='__main__':
    main()
