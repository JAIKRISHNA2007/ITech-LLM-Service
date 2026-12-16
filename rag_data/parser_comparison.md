# Parser comparison (measured outputs)

Source: https://static.pib.gov.in/WriteReadData/specificdocs/documents/2023/may/doc202351190201.pdf

Page 9 is a deliberately rasterized scan simulation; OCR/vision outputs are available for manual review.

| Page | Type | Tool | Output | Notes |
|---:|---|---|---|---|
| 4 | text | PyMuPDF | 118 words; overlap 1.00 | selected |
| 4 | text | pdfplumber | 118 words; overlap 1.00 | not selected |
| 5 | text | PyMuPDF | 167 words; overlap 1.00 | selected |
| 5 | text | pdfplumber | 167 words; overlap 1.00 | not selected |
| 9 | scan (rasterized) | RapidOCR | 119 words; reference overlap 1.00 | selected; manual review required |
| 9 | scan (rasterized) | Gemini vision | 0 words; reference overlap 0.00 | Vision unavailable: HTTPStatusError |
| 10 | text | PyMuPDF | 55 words; overlap 1.00 | selected |
| 10 | text | pdfplumber | 55 words; overlap 1.00 | not selected |
| 11 | text | PyMuPDF | 46 words; overlap 0.97 | not selected |
| 11 | text | pdfplumber | 47 words; overlap 0.97 | selected |
| 12 | text | PyMuPDF | 61 words; overlap 1.00 | selected |
| 12 | text | pdfplumber | 61 words; overlap 1.00 | not selected |
| 14 | text | PyMuPDF | 193 words; overlap 1.00 | selected |
| 14 | text | pdfplumber | 193 words; overlap 1.00 | not selected |
| 18 | table | PyMuPDF find_tables | 351 words; 11/11 row/header markers | not selected |
| 18 | table | pdfplumber | 387 words; 11/11 row/header markers | selected |
| 20 | text | PyMuPDF | 177 words; overlap 1.00 | selected |
| 20 | text | pdfplumber | 177 words; overlap 1.00 | not selected |
| 22 | text | PyMuPDF | 66 words; overlap 1.00 | selected |
| 22 | text | pdfplumber | 66 words; overlap 1.00 | not selected |
