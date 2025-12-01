# ThesisForge

A multi-agent RAG-based academic thesis writing system with strict anti-hallucination, citation integrity, and plagiarism prevention controls.

## Features

- 🤖 **Multi-Agent Architecture**: Planner, Retriever, Writer, CitationVerifier, Paraphraser, Evaluator
- 📚 **RAG-Powered Writing**: All content grounded in retrieved sources
- ✅ **Citation Verification**: Every claim validated against source chunks
- 🛡️ **Anti-Hallucination**: Strict verification with DATA GAP reporting
- 📝 **Plagiarism Prevention**: Lexical overlap detection and automatic paraphrasing
- 📊 **Quality Metrics**: Readability, coherence, and verification scores

## Installation

```bash
cd thesisforge
pip install -r requirements.txt
```

## Configuration

Create a `.env` file:

```env
PINECONE_API_KEY=your_pinecone_key
PINECONE_INDEX_NAME=thesisforge
OPENROUTER_API_KEY=your_openrouter_key  # or GROQ_API_KEY
EMBEDDING_MODEL=all-MiniLM-L6-v2
LLM_MODEL=meta-llama/llama-3.1-70b-instruct
```

## Running

```bash
uvicorn thesisforge.main:app --reload
```

## API Endpoints

| Endpoint | Method | Description |
|----------|--------|-------------|
| `/thesis/generate` | POST | Generate thesis chapter |
| `/documents/upload` | POST | Upload & index PDF |
| `/bibliography` | GET/POST | Manage references |

## License

MIT
