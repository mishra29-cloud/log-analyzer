# Log Analyzer with LLM Summarization

> Feed it a build log. Get back a root cause, category, and fix — powered by AI.

![Python](https://img.shields.io/badge/Python-3.13-blue)
![Ollama](https://img.shields.io/badge/Ollama-Local_LLM-green)
![License: MIT](https://img.shields.io/badge/License-MIT-yellow)

## What it does

Takes a raw CI/CD log file (any size), extracts only the error-relevant lines using regex and heuristics, sends the focused error region to an LLM, and returns a structured diagnosis: failure category, root cause, detailed analysis, and suggested fix.

**The key insight:** Don't send the whole log to an LLM. Extract first, summarize second. This saves cost, improves accuracy, and respects token limits.

## Quick Start

```bash
git clone https://github.com/mishra29-cloud/log-analyzer.git
cd log-analyzer
python -m venv venv && source venv/bin/activate
pip install requests

# Install Ollama (free, local): https://ollama.ai
ollama pull llama3.2

# Analyze a log
python -m src.log_analyzer tests/fixtures/db_timeout.log
```

## Architecture
Log file → [Regex Parser] → Error region → [LLM Client] → Structured report

│                               │

Extracts only              Strategy Pattern:

errors + stack             Ollama / OpenAI /

traces (saves $)           Anthropic — pluggable

## Example Output
Category:       database_error

Confidence:     high

ROOT CAUSE:     Server not running on host 'db-staging' on port 5432

SUGGESTED FIX:  Verify database server is running and accessible

## Supported LLM Providers

| Provider | Cost | Setup |
|----------|------|-------|
| Ollama (default) | Free | `ollama pull llama3.2` |
| OpenAI | ~$0.002/analysis | `export OPENAI_API_KEY=...` |
| Anthropic | ~$0.001/analysis | `export ANTHROPIC_API_KEY=...` |

```bash
# Switch providers with --provider flag
python -m src.log_analyzer logs/error.log --provider openai
python -m src.log_analyzer logs/error.log --provider anthropic
```

## Design Decisions

**Preprocessing before LLM:** Regex extracts errors + stack traces first. A 2000-line log becomes 50 focused lines. This cuts LLM cost by 95% and improves accuracy.

**Pluggable LLM interface:** Abstract base class with provider-specific implementations. Adding a new provider = one new file, zero changes to existing code.

**Prompts as separate files:** The prompt template lives in `prompts/analyze.txt`, not hardcoded in Python. Change the prompt without touching code. Version it in git.

**Graceful degradation:** If the LLM returns invalid JSON (it happens), the analyzer falls back to showing raw text instead of crashing.

## What's Next

- [ ] Web UI with FastAPI for drag-and-drop log upload
- [ ] Fingerprint caching — hash error regions, skip LLM for repeated failures
- [ ] Batch mode — analyze all logs in a directory
- [ ] Evaluation harness — test prompt changes against known failures
- [ ] Jenkins integration — auto-analyze failed builds

## License

MIT — [Sakshi Dwivedi](www.linkedin.com/in/sakshi-dwivedi-241a05176)
EOF


