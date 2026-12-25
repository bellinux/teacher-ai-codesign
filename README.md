# Teachers designing physical computing activities with peers and with AI assistants

Data, analysis and materials of the study *From Peer to Co-Pilot: Teachers Designing Physical Computing Activities With Artificial Intelligence* (Amanda Sandoval, Alessio Bellino and Jorge Baier, Pontificia Universidad Católica de Chile).

Twenty-one in-service secondary teachers in Chile designed physical computing activities in three conditions: with other teachers, with a scaffolded AI assistant, and with the same assistant given access to a corpus of activity ideas (RAG). Ten raters scored the 40 resulting activities.

| Folder | Content |
|---|---|
| [`data/`](data/) | the data of the study: sessions, chats with the assistants, questionnaires, ratings and the 40 activities |
| [`notebook/`](notebook/) | the statistical analysis. To read it, open `analysis.ipynb` here on GitHub, or download `analysis.html` |
| [`assistants/`](assistants/) | instructions and reference files of the two assistants |
| [`corpus/`](corpus/) | the 4,200 activity ideas consulted by the RAG assistant, and the scripts that generated them |

Chats, activities and corpus are in Spanish, the language of the study.

## Run the analysis again

```bash
pip install -r requirements.txt
cd notebook
python build_analysis.py
```

This runs the whole analysis on the files in `data/` and writes `analysis.ipynb` and `analysis.html`. It takes less than a minute. `clmm.R` fits the ordinal mixed models with the R package `ordinal`; the notebook fits the same models in Python.

## Not included

The audio recordings of the groups are not shared. The closing group discussion is reported only in summary, in the article.
