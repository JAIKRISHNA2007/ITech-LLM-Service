from pathlib import Path
root=Path(__file__).resolve().parent
readme=root/'README.md'; original=readme.read_text(encoding='utf-8').split('\n<!-- M2 START -->')[0].rstrip()
parser=root/'rag_data/parser_comparison.md'; report=root/'report.md'
if not parser.exists() or not report.exists(): raise SystemExit('Run ingestion and full evaluation before updating README.')
reporttext=report.read_text(encoding='utf-8'); table=reporttext.split('| Metric |',1)[1].split('\n\n',1)[0]
section='''

<!-- M2 START -->
# Lab 2 — M2 Chat with Your Document

Project domain: rural land monitoring; selected pages of the official [SVAMITVA reform booklet (May 2023)](https://static.pib.gov.in/WriteReadData/specificdocs/documents/2023/may/doc202351190201.pdf). Page 9 is an image-only rasterized test sample, not a historical physical scan. Original page numbering is retained. No private documents are uploaded.

```mermaid
flowchart TD
 A[Public PDF: laptop] --> B[Text, table, OCR parsing]
 B --> C[120-word chunks with 30-word overlap; whole tables]
 C --> D[Document embeddings and small repository store]
 D --> E[Render: hybrid BM25 and vector search]
 Q[Question and history] --> R[Standalone question rewrite]
 R --> E
 E --> F[RRF top 20 and cross-encoder rerank]
 F --> G[Top 5 and score gate]
 G -->|Low score| H[I don't know]
 G -->|Sufficient score| I[M1 provider router]
 I --> J[Answer with validated page citations]
 J --> K[M1 cache]
```

`POST /answer` accepts `{"question":"What application allows beneficiaries to access property cards?","history":[]}` and returns `answer`, `found`, and `citations` (`source`, `page`, `quote`). The store is indexed locally using `python ingest.py`; only lightweight search and remote model calls run on Render. Re-index when changing the embedding model. The original `/chat` and `/extract` endpoints remain intact.

## Parser comparison

'''+parser.read_text(encoding='utf-8').replace('# Parser comparison (measured outputs)\n','',1)+'''\n## Evaluation: baseline vs improved\n\n| Metric |'''+table+'''\n\nFull measurements and failure analysis: [report.md](report.md); [golden.json](golden.json); [eval_details.json](eval_details.json). Review all failures and OCR/table outputs manually before submission.\n\n## CI gate\n\nGitHub Actions runs unit tests and a stratified 10-question evaluation with a 70% minimum score. Store provider keys as GitHub Actions secrets, never in the repository. Add actual green and red run screenshots here after verifying both runs.\n'''
readme.write_text(original+section+'\n',encoding='utf-8')
print('README updated from measured parser/evaluation results.')
