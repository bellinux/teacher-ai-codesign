# Data

One file for each kind of data. Nothing in this folder is computed or copied from another file. Participants are identified only by numbers.

| File | Content |
|---|---|
| `sessions.csv` | the 51 sessions: condition, session, round, status given by the researcher, and whether it is analyzed. `minutes_noted` and `researcher_note` are filled for the human groups, which have no other record; the note is also filled for the excluded sessions, where it gives the reason. In five notes on the human groups, details of private conversations were replaced with "off-topic" to protect the participants |
| `chats/<session>.html` | chat of each AI session, exported from Google. Each file has the three rounds of one session name. The times of the AI sessions are computed from here. `rag_1` was exported in a time zone two hours ahead. In the names, `standard` is the Scaffolded assistant. Images and files attached by the teachers are not included |
| `coding.csv` | yes/no codes of the human coder and of the model for the 32 analyzed AI sessions. One human code is empty |
| `usability_scaffolded.csv`, `usability_rag.csv` | answers to the 16 items of the Chatbot Usability Questionnaire (1 to 5) |
| `expert_ratings.csv` | scores of the 10 raters for the 40 activities. Criteria: 1 relation to objectives, 2 clarity of design, 3 abstraction and algorithms, 4 decomposition and patterns, 5 physical components, 6 feasibility and resources, 7 contextualization, 8 creativity of the scenario |
| `comparative_questionnaire.csv` | answers of the 21 teachers on the three modalities (1 to 5) |
| `activities/` | the 40 activities written by the teachers, as they were rated |

The analysis is in [`../notebook/analysis.ipynb`](../notebook/analysis.ipynb).
