# Corpus of activity ideas

4,200 ideas: 20 for each of the 210 valid combinations of two or three components (35 pairs and 175 triples) with at least one input and one output. They were generated with Gemini 3 Pro (preview). The checks covered the structure of the files, not the quality of the ideas.

| File | Content |
|---|---|
| `dataset_gemini_es_2c.csv`, `dataset_gemini_es_3c.csv` | the files given to the RAG assistant: title, description, ages, difficulty and components |
| `dataset_gemini_es_2c/`, `dataset_gemini_es_3c/` | the full output of the model, one JSON file for each combination |
| `scripts/` | the scripts, as they were used. Their comments and messages are partly in Italian |

Order of the scripts:

1. `gen-2-components.py`, `gen-3-components.py`: generate the ideas. They read the key of the Gemini API from the environment variable `GEMINI_API_KEY`
2. `json-cec.py`: finds files that are not valid JSON
3. `fixbracket.py`: closes truncated files
4. `filter-incomplete.py`: sets aside the files with ideas that do not use the requested components
5. `gen-csv-from-dataset.py`: writes the CSV files
