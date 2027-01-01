# AstroMind

A psychological support chat companion for astronauts on long missions, built with
Python, LangChain and IBM Granite.

AstroMind answers a crew member's message using passages found in NASA documents
(retrieval-augmented generation, or RAG). It also estimates mood and risk for each
message and stores the conversation in a local database with the messages encrypted.

> **Prototype for learning, not medical advice.** AstroMind does not replace a health
> professional and is not a NASA product. Risk alerts are only saved in the local
> database: nobody is notified.

## What it does

- **Chat** in a Streamlit web page, with the session's conversation history sent to the model.
- **RAG:** finds the most relevant passages in the NASA PDFs and adds them to the prompt.
- **Checked answers:** the model must return JSON with five fields, validated with Pydantic.
- **Mood and risk:** a wellness score from 0 to 100 and a LOW, MEDIUM or HIGH risk level.
  A keyword check can raise the model's risk level but never lower it.
- **Coping strategies:** three suggestions selected for the detected mood (returned by the
  backend, not yet shown in the chat page).
- **Storage:** sessions, messages, mood scores, alerts and summaries in SQLite. Messages and
  alert texts are encrypted with Fernet when a key is set.
- **Session summary:** a function that asks the model for a short handover note (not yet
  connected to the chat page).

## How it works

```mermaid
flowchart TD
    A[User message] --> B[Search ChromaDB for 2 relevant passages]
    P[NASA PDFs] --> Q[Extract text and split into chunks] --> R[(ChromaDB)]
    R --> B
    B --> C[Build prompt: instructions + mission + passages + history + message]
    C --> D[IBM Granite on watsonx.ai]
    D --> E[Validate the JSON answer]
    E --> F[Mood, risk and coping strategies]
    F --> G[(SQLite, encrypted messages)]
    F --> H[Streamlit chat]
```

1. `knowledge/ingestion.py` reads the PDFs with PyMuPDF and splits them into chunks of
   about 2,000 characters.
2. `knowledge/vectorstore.py` turns the chunks into vectors with the all-MiniLM-L6-v2 model,
   which runs locally, and saves them in ChromaDB. This happens once.
3. For each message, `orchestration/chain.py` retrieves the 2 closest chunks and keeps the
   first 300 characters of each, because the small Granite model is unreliable with long prompts.
4. The model is called again, up to 3 times in total, if it returns an empty answer.
5. The answer is validated, scored, saved and displayed.

## Tech stack

| Part | Tools |
|---|---|
| Interface | Streamlit |
| LLM | IBM Granite (`ibm/granite-4-h-small`) on watsonx.ai |
| Orchestration | LangChain, Pydantic |
| Document search | PyMuPDF, ChromaDB, all-MiniLM-L6-v2 embeddings |
| Data | SQLite, Fernet encryption (`cryptography`) |
| Tests | pytest |

## Setup

You need Python 3.12 and an [IBM watsonx.ai](https://www.ibm.com/products/watsonx-ai) project
with an API key.

### 1. Install

```bash
git clone https://github.com/realjewo12/AstroMind.git
cd AstroMind
python -m venv venv
source venv/bin/activate        # Windows: venv\Scripts\activate
pip install -r requirements.txt
```

### 2. NASA documents

The PDFs are **not included** in this repository. If `knowledge/docs/` has no PDF, the app
downloads two public NASA documents at the first start:

- [Human Research Program Integrated Research Plan](https://www.nasa.gov/wp-content/uploads/2015/06/human_research_program_integrated_research_plan.pdf)
  (2015 version)
- [Evidence Report: Risk of Adverse Cognitive or Behavioral Conditions and Psychiatric Disorders](https://ntrs.nasa.gov/citations/20160004365)
  (2016)

To use other documents, such as
[NASA-STD-3001, Volume 2](https://www.nasa.gov/reference/NASA-std-3001v2/), put the PDFs in that
folder before starting: nothing is downloaded then. To index new documents later, delete
`data/chroma/` and start the app again.

### 3. Configure

Copy `.env.example` to `.env` and fill in:

| Variable | Value |
|---|---|
| `WATSONX_API_KEY` | your IBM Cloud API key |
| `WATSONX_PROJECT_ID` | your watsonx.ai project ID |
| `WATSONX_URL` | your region's address, for example `https://eu-de.ml.cloud.ibm.com` |
| `WATSONX_MODEL_ID` | `ibm/granite-4-h-small` |
| `ASTROMIND_DB_KEY` | the key printed by the command below |
| `PUBLIC_DEMO` | `false` on your computer, to save conversations. If it is missing, the app runs as a public demo: nothing is saved and messages are limited |
| `DEMO_DAILY_LIMIT` | public demo only: messages per day for all visitors together (15 if missing) |

```bash
python -c "from cryptography.fernet import Fernet; print(Fernet.generate_key().decode())"
```

Replace the example key before starting: the app stops if the key is not valid. If the variable
is empty, the app runs but stores messages **without encryption**. Never commit `.env`.

### 4. Run

```bash
streamlit run app.py
```

The first message takes longer: the embedding model (about 79 MB) is downloaded and the PDFs
are indexed.

## Tests

| Command | Checks | Needs |
|---|---|---|
| `pytest tests/test_core.py` | mood, risk and coping logic | nothing |
| `pytest tests/test_knowledge.py` | document search, no duplicate indexing | the PDFs |
| `pytest tests/test_day5.py` | full session, encryption, alert, summary | watsonx.ai credentials |
| `python -m tests.test_chain` | three-turn conversation | the PDFs and watsonx.ai credentials |

`tests/test_llm.py` is a manual connection check: it calls the model as soon as it is loaded, so
running plain `pytest` also needs credentials.

## Project structure

```
app.py            Streamlit entry point
ui/               chat page
orchestration/    main chain, conversation memory, answer validation
llm/              watsonx.ai client and prompts
knowledge/        PDF reading and vector search
core/             mood engine, coping strategies, session summary
data/             SQLite database layer
tests/            tests
NOTES.md          development log: decisions, bugs and fixes
```

## Current limits

- The astronaut name and the mission context are fixed in `app.py`; there is no login.
- The mood dashboard and the alert panel are not built yet.
- Conversations are saved but cannot be reopened in the chat page.
- Risk keywords are a simple list and can miss or misread a message.

## AI assistance
 
- **Code:** I wrote the code files. AI helped me test them and correct them when needed.
- **Public demo mode:** AI wrote `knowledge/download.py` and the demo changes in `app.py`,
  `ui/chat.py` and `knowledge/vectorstore.py` (notices, message limits, temporary storage).
- **Written entirely by AI:** this README, `NOTES.md`, `requirements.txt`,
  `AstroMind-Sprint Planning.html` and `astromind-system-design-architecture-v2-0.html`.

## Author

Jeanne Grace Dibena Bwame, [github.com/realjewo12](https://github.com/realjewo12)
