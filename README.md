# Grounded-Answer-RAG

A retrieval-augmented generation (RAG) evaluation project that indexes a company policy PDF in ChromaDB and asks Gemini grounded questions about its contents.

The project uses strict, document-only answer generation: answers must include page citations, and unsupported questions receive an exact refusal response.

## Features

- Extracts PDF text by page with PyMuPDF
- Splits text into overlapping chunks
- Generates embeddings with Gemini
- Stores and retrieves vectors in persistent ChromaDB
- Refuses answers that fail a cosine-distance threshold
- Generates structured JSON responses with Pydantic
- Adds inline `[Page X]` citations
- Retries embedding and generation requests with exponential backoff
- Saves evaluation results to `rag_eval_results.json`

## Project Files

- `pdf_search_solution.py` - indexes `company_policy.pdf` and demonstrates vector search
- `grounded_qa_solution.py` - runs grounded question-answer evaluation
- `company_policy.pdf` - source company policy document
- `rag_eval_results.json` - latest evaluation output
- `requirement.txt` - Python dependencies
- `chroma_db/` - persistent ChromaDB storage

## Requirements

- Python 3.10 or later
- A Google Gemini API key

## Installation

```powershell
cd "C:\Thoorig InfoTech\RAG"
python -m venv .venv
.venv\Scripts\Activate.ps1
python -m pip install -r requirement.txt
```

Create a `.env` file in the project directory:

```env
GEMINI_API_KEY=your_api_key_here
MODEL_NAME=gemini-3.5-flash
EMBED_MODEL=gemini-embedding-001
```

`MODEL_NAME` and `EMBED_MODEL` are optional; the values above are their defaults.

## Usage

### 1. Index the policy PDF

```powershell
python pdf_search_solution.py
```

This creates or updates the `company_policy` collection in `chroma_db/`.

### 2. Run grounded QA evaluation

```powershell
python grounded_qa_solution.py
```

The script retrieves the top four relevant chunks, checks the nearest cosine distance, and generates an answer only when the retrieved context is sufficiently relevant.

Results are printed to the terminal and saved to `rag_eval_results.json`.

## Grounding and Refusal

The answer pipeline has two safeguards:

1. **Retrieval threshold** - if the minimum cosine distance is greater than `0.55`, the question is refused before model generation.
2. **Strict grounded generation** - the model is instructed to use only retrieved context and must cite the source page for every factual statement.

Unsupported answers use:

```text
Insufficient context in the provided documents.
```

The generated response has this structure:

```json
{
  "answer": "The policy states ... [Page 1]",
  "cited_pages": [1],
  "is_grounded": true
}
```
