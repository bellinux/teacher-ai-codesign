# The two assistants

Both assistants were Gemini Gems running on Gemini 3 Flash.

| File | Content |
|---|---|
| `instructions-scaffolded.es.md` | instructions of the Scaffolded assistant, in Spanish |
| `instructions-rag.es.md` | instructions of the RAG assistant, in Spanish. It also consults the corpus |
| `instructions-*.en.pdf` | English translations |
| `activity-model.md`, `pseudocode.s.txt` | reference files given to both assistants |

To create them again, make a new Gem in Gemini, paste the instructions and add `activity-model.md` and `pseudocode.s.txt` as knowledge files. For the RAG assistant, also add the two files `dataset_gemini_es_2c.csv` and `dataset_gemini_es_3c.csv` from [`../corpus/`](../corpus/). In the file names of the chats, the Scaffolded assistant is called `standard`.
