"""Builds and runs analysis.ipynb and exports analysis.html.   python build_analysis.py"""
import re, sys
import nbformat as nbf, nbclient
from nbconvert import HTMLExporter

nb = nbf.v4.new_notebook(); C = nb.cells
md = lambda s: C.append(nbf.v4.new_markdown_cell(s.strip()))
py = lambda s: C.append(nbf.v4.new_code_cell(s.strip()))

md(r'''
# From Peer to Co-Pilot: analysis notebook

This notebook computes the quantitative results of the article from the original data of the study. The original files are never changed.
Where something in the original data cannot be used as it is, the notebook says **what the original data say, what is used instead, and why**; from that point on, the whole analysis uses the new value. All of these cases are collected in section 2.
The comments in the code (lines that begin with `#`) say what each step does.

Each kind of data comes from **one source only**: the original record when it exists, otherwise the only record there is.

| Data | Only source | File |
|---|---|---|
| Which sessions are analyzed | notes of the researcher on each session | `sessions.csv` |
| Times of the AI sessions | chat logs: the time of every message | `chats/*.html` |
| Times of the human groups | times noted by the researcher; there is no chat, and the audio recordings were too noisy to be transcribed | `sessions.csv` |
| Coding of the chats | yes/no codes of the human coder and of the model | `coding.csv` |
| Usability | answers of each teacher to the 16 items | `usability_scaffolded.csv`, `usability_rag.csv` |
| Activity ratings | scores of each of the 10 raters | `expert_ratings.csv` |
| Comparative questionnaire | answers of each teacher | `comparative_questionnaire.csv` |
''')
py(r'''
import re, html, pathlib, warnings
import numpy as np, pandas as pd
from scipy import stats
from IPython.display import display

# Statistical functions written for this article: effect sizes, equivalence test (TOST),
# kappa, intraclass correlation and ordinal mixed model
from stats_paper import *

warnings.filterwarnings("ignore")
pd.set_option("display.max_colwidth", None, "display.max_rows", 60)

# Folder with the original data
DATA = pathlib.Path("../data")
''')

# ------------------------------------------------------------------ 1
md(r'''
## 1. Sessions

21 teachers took part in three rounds. Each round had 7 sessions with the RAG assistant, 7 with the Scaffolded assistant and 3 human groups: 51 sessions.
''')
py(r'''
# One row for each of the 51 sessions, with the notes of the researcher
log = pd.read_csv(DATA / "sessions.csv", keep_default_na=False)

# Says whether a session is analyzed and, if not, why it is excluded
def outcome(s):
    if s.analyzed == "yes": return "analyzed"
    if s.condition == "Human-Human": return "excluded: used external LLMs"
    if "legacy features" in s.researcher_note: return "excluded: used other Gemini features"
    if s.status == "Complete (Invalid)": return "excluded: no chat log"
    return "excluded: no usable activity"
log["outcome"] = log.apply(outcome, axis=1)

# Count the sessions by outcome and by modality
order = ["Scaffolded AI", "RAG AI", "Human-Human"]
sessions = log.groupby(["outcome", "condition"]).size().unstack(fill_value=0)[order]
sessions["total"] = sessions.sum(axis=1)
sessions.loc["all sessions"] = sessions.sum()

# Stop here if the counts are not the expected ones (40 analyzed and 11 excluded)
assert sessions.total.tolist() == [40, 2, 7, 1, 1, 51]
display(sessions)
''')
# ------------------------------------------------------------------ 2
md(r'''
## 2. Times from the chats, and decisions on the data

### 2.1 The original data: the chat log
The exported chats give the time of every message sent by the teacher. The time of a session goes from the first to the last message of the round, in whole minutes.
''')
py(r'''
# Clock windows used only to assign each message to a round: they are wider than the 26 minutes of work and do not enter the times
ROUND = {1: ("7:20", "7:57"), 2: ("7:57", "8:28"), 3: ("8:28", "9:10")}

# Small functions for the times
clock = lambda t: int(t.split(":")[0]) * 60 + int(t.split(":")[1])                                # "7:20" -> minutes from midnight
hhmmss = lambda t: f"{int(t // 60)}:{int(t % 60):02d}:{int(round(t % 1 * 60)):02d}"               # minutes from midnight -> "7:20:00"
whole = lambda x: int(np.floor(x + .5))                                                           # rounds to whole minutes

# Reads the chats of one session and gives the time of every message sent by the teacher
def messages(session):
    text = (DATA / "chats" / f"{session}.html").read_text(encoding="utf-8", errors="ignore")
    # keep only the visible text of the page
    text = re.sub(r"<(script|style).*?</\1>|<[^>]+>", " ", text, flags=re.S)
    text = re.sub(r"\s+", " ", html.unescape(text))
    # find the time written next to each message
    found = re.findall(r"(?:Hiciste la petici.n|Prompted) .*?(?:Jan 8, 2026,|8 ene 2026,) (\d{1,2}):(\d\d):(\d\d)", text)
    out = sorted(int(h) * 60 + int(m) + int(s) / 60 for h, m, s in found)
    # one chat (rag_1) was exported in a time zone two hours ahead
    return [t - (120 if out[0] > clock("9:15") else 0) for t in out]

# The analyzed AI sessions
times = log[(log.outcome == "analyzed") & (log.condition != "Human-Human")]
times = times.drop(columns=["status", "minutes_noted", "analyzed", "researcher_note", "outcome"]).reset_index(drop=True)

# For each session, the messages sent during its round
chat = {}
for q in times.itertuples():
    start, end = (clock(t) for t in ROUND[q.round])
    chat[(q.session, q.round)] = [t for t in messages(q.session) if start <= t < end]

# Time of the session = from the first to the last message
keys = list(zip(times.session, times["round"]))
times["messages"] = [len(chat[k]) for k in keys]
times["first message"] = [hhmmss(chat[k][0]) for k in keys]
times["last message"] = [hhmmss(chat[k][-1]) for k in keys]
times["minutes_chat"] = [whole(chat[k][-1] - chat[k][0]) for k in keys]
display(times.rename(columns={"minutes_chat": "minutes"}).style.hide(axis="index"))
''')
md(r'''
### 2.2 Messages that are not part of the work on the activity
In three of the 32 sessions, some messages at the beginning or at the end are not about the evaluated activity. There the time goes from the first to the last message that is.
''')
py(r'''
# The three sessions with a different time: session, round, first and last message counted, reason
CHANGES = [
 ("standard_3", 3, 2, 11, "Message 1 only asks what the assistant can do (\"que puedes hacer?\"); the work begins almost 7 minutes later. Message 12 sends the finished file to another AI, 20 minutes after the end."),
 ("standard_3", 1, 1, 11, "Messages 12 and 13 ask for two further activities. Only the first activity was evaluated."),
 ("rag_5", 2, 1, 5, "With message 5 the activity is in its final format. The later messages are mostly about other subjects or ask for variations and repetitions.")]

times["minutes"] = times.minutes_chat          # all the others keep the time of the whole chat
shown = []
for session, rnd, first, last, why in CHANGES:
    c = chat[session, rnd]
    this = (times.session == session) & (times["round"] == rnd)
    before = times.loc[this, "minutes"].item()
    after = whole(c[last - 1] - c[first - 1])
    times.loc[this, "minutes"] = after
    shown.append([session, rnd, f"1 to {len(c)}", before, f"{first} to {last}", after, why])
display(pd.DataFrame(shown, columns=["session", "round", "messages in the chat", "minutes", "messages counted", "minutes used", "reason"]).style.hide(axis="index"))

# Minutes used from here on: S = Scaffolded, R = RAG, H = human groups (times noted by the researcher)
S, R = (times[times.condition == c].minutes.values.astype(float) for c in order[:2])
H = log[(log.condition == "Human-Human") & (log.outcome == "analyzed")].minutes_noted.values.astype(float)
''')
md(r'''
### 2.3 Decisions on the other data

| Data | Original data | What is done | Why |
|---|---|---|---|
| Sessions | 51 | 40 analyzed, 11 excluded | reasons and counts in section 1 |
| Human groups | two activities incomplete (Act 21 without title, Act 40 without solution steps and extension) | kept | they contain a usable activity; section 6 repeats the result without them |
| AI sessions | in three, another AI or a document drafted with AI was also used (`rag_7` round 1, `standard_3` round 3, `standard_5` round 2) | kept | the study assistant was used too; section 3 repeats the result without them |
| Human coding | one code is empty: delegation of technical work, `standard_2` round 2 | the session is left out of that category only (N = 31) | there is no human answer to compare; filling it in now, with the answer of the model already known, would bias the agreement |
| Activity ratings | 3 of 3200 scores are 0, on a scale from 1 to 4 | kept as an extra lowest category | 0 is below the lowest score, so it is treated as such; section 6 repeats the result without them |
| Activity ratings | 3 scores are missing | left empty | the model uses the other scores of the same activity |
| CUQ | one teacher has no questionnaire for the Scaffolded assistant | N = 20 instead of 21 | not answered |
| CUQ | three questionnaires have unanswered items (two Scaffolded, one RAG) | in the scores and in their comparison, but not in Cronbach's alpha | alpha needs complete questionnaires; section 5.1 repeats the comparison without them |
| Comparative questionnaire | one teacher did not answer the question on student interest | N = 20 for that question | not answered |
''')

# ------------------------------------------------------------------ 3
md(r'''
## 3. Generation time

AI sessions: the times of section 2. Human groups: the times noted by the researcher, the only record there is.
''')
md("### Table 2. Activity generation time by modality")
py(r'''
# Descriptive statistics of the minutes of each modality
T = {"Scaffolded AI": S, "RAG AI": R, "Human-Human": H}
time_table = {k: [len(v), v.mean(), v.std(ddof=1), np.median(v), v.min(), v.max()] for k, v in T.items()}
rows = [[f"{n}", f"{mean:.2f}", f"{sd:.2f}", f"{median:.2f}", f"{low:.0f} – {high:.0f}"] for n, mean, sd, median, low, high in time_table.values()]
display(pd.DataFrame(rows, index=T, columns=["N", "Mean (min)", "SD", "Median", "Range"]))

# How much less time the assistants took, in percent of the mean of the human groups
reduction = {k: 100 * (1 - T[k].mean() / H.mean()) for k in order[:2]}
print("Reduction of the mean time against the human groups:", ", ".join(f"{k} {v:.0f}%" for k, v in reduction.items()))
print("Human groups that reached the 26-minute limit:", int((H == 26).sum()), "of", len(H))
''')
md("### Table 3. Statistical analysis of generation times")
py(r'''
# Kruskal-Wallis: is there any difference among the three modalities?
kw = stats.kruskal(S, R, H)

# Mann-Whitney: which pairs differ? Each result is (U, p, effect size RBC)
hs = rbc_mwu(H, S)          # human groups against Scaffolded
hr = rbc_mwu(H, R)          # human groups against RAG
sr = rbc_mwu(S, R)          # Scaffolded against RAG

rows = [["Kruskal-Wallis", "Global difference", f"H = {kw[0]:.2f}", f"{kw[1]:.4f}", "–"]]
for name, (U, p, effect) in [("Human vs. Scaffolded AI", hs), ("Human vs. RAG AI", hr), ("Scaffolded vs. RAG", sr)]:
    rows.append(["Mann-Whitney U", name, f"U = {U:.1f}", f"{p:.4f}", f"{effect:.3f}"])
display(pd.DataFrame(rows, columns=["Test", "Comparison", "Statistic", "p-value", "Effect size (RBC)"]).style.hide(axis="index"))
''')
md("### Checks on the time result")
py(r'''
# Check 1. Stricter count: the sessions without a usable activity count as 26 minutes (the limit),
# and the three sessions of section 2.2 keep the time of the whole chat
full = [times.minutes_chat[times.condition == c].values for c in order[:2]]
failed = [int(((log.condition == c) & (log.outcome == "excluded: no usable activity")).sum()) for c in order[:2]]
strict_times = [np.r_[x, [26] * n] for x, n in zip(full, failed)]
at26 = [rbc_mwu(H, x)[1] for x in strict_times]          # p-values
mean26 = [x.mean() for x in strict_times]
print("Mean times in this check:", ", ".join(f"{x:.1f}" for x in mean26), "| p with Bonferroni over three comparisons:", ", ".join(f"{3 * x:.3f}" for x in at26))

# Check 2. Did the teachers get faster from one round to the next?
by_round = times.groupby("round").minutes.mean()
print("Mean AI time in rounds 1, 2 and 3:", ", ".join(f"{x + 1e-9:.1f}" for x in by_round))

# Check 3. Without the three sessions in which another AI tool or an AI-drafted document was also used
other_ai = {("rag_7", 1), ("standard_3", 3), ("standard_5", 2)}
keep = ~times.apply(lambda q: (q.session, q["round"]) in other_ai, axis=1)
no_other = [rbc_mwu(H, times[keep & (times.condition == c)].minutes.values)[1] for c in order[:2]]

rows = [[f"{p:.4f}" for p in v] for v in ([hs[1], hr[1]], at26, no_other)]
display(pd.DataFrame(rows, columns=["Human vs. Scaffolded AI (p)", "Human vs. RAG AI (p)"], index=[
    "main result",
    f"sessions without a usable activity ({failed[0]} + {failed[1]}) counted as 26 minutes, and the whole chat for the three sessions of section 2.2",
    "without the three sessions in which another AI was also used"]))

# Check 4. Difference between the two assistants, with its 90% confidence interval
eq_p, eq_diff, eq_ci = tost_ind(S, R, 2)
print(f"Scaffolded - RAG: {eq_diff:.1f} minutes, 90% CI [{eq_ci[0]:.1f}, {eq_ci[1]:.1f}]; equivalence within 2 minutes: p = {eq_p:.2f}")
''')

# ------------------------------------------------------------------ 3
md(r'''
## 4. Coding of the chats

One code per analyzed AI session (32) and category, by the human coder and by the model.
''')
md("### Table 8. Human-LLM coding agreement")
py(r'''
# One row for each analyzed AI session, with the codes of the human coder and of the model (yes/no)
codes = pd.read_csv(DATA / "coding.csv")
assert len(codes) == 32
as_number = {"yes": 1, "no": 0}
human = lambda category: codes[category + "_human"].map(as_number)
model_code = lambda category: codes[category + "_llm"].map(as_number)

CATEGORIES = {"Delegate technical": "delegate_technical",
              "Substantial pedagogical modification": "substantial_modification",
              "Formatting iteration": "formatting_iteration",
              "Adapted for special needs": "special_needs"}
coding_table = {}
for name, category in CATEGORIES.items():
    h, a = human(category), model_code(category)
    both = h.notna() & a.notna()                      # sessions with both codes
    h, a = h[both].astype(int), a[both].astype(int)
    # yes of the human, yes of the model, same answer, % of agreement, Cohen's kappa, number of sessions
    coding_table[name] = [int(h.sum()), int(a.sum()), int((h == a).sum()), 100 * (h == a).mean(), kappa(h, a), len(h)]

rows = [[v[0], v[1], v[2], f"{v[3]:.2f}", f"{v[4]:.2f}", v[5]] for v in coding_table.values()]
display(pd.DataFrame(rows, index=coding_table, columns=["Human (yes)", "LLM (yes)", "Matches", "Exact agreement (%)", "Cohen's kappa", "N"]))

# In the sessions without substantial changes, did the teacher ask only for changes of format?
not_modified = human("substantial_modification") == 0
print("Sessions not coded as substantially modified:", int(not_modified.sum()),
      "| of these, with formatting iteration:", int((not_modified & (human("formatting_iteration") == 1)).sum()))
''')
md(r'''
**From section 2.** One human code is missing (delegation of technical work, session `standard_2`, round 2). That session is left out of that category only, so N = 31.
''')

# ------------------------------------------------------------------ 4
md(r'''
## 5. Usability (CUQ)

16 items from 1 to 5. The even items are negative and are recoded as 6 minus the answer. The score goes from 0 to 100.
''')
py(r'''
ITEMS16 = [str(i) for i in range(1, 17)]
ODD, EVEN = ITEMS16[::2], ITEMS16[1::2]          # odd items are positive statements, even items are negative

cuq = {}
for name, file in {"Scaffolded AI": "usability_scaffolded.csv", "RAG AI": "usability_rag.csv"}.items():
    answers = pd.read_csv(DATA / file)[ITEMS16]

    # Recoded answers: 5 is always the most favorable one (used for Cronbach's alpha)
    recoded = answers.copy()
    recoded[EVEN] = 6 - recoded[EVEN]
    complete = recoded.notna().all(axis=1)        # True if the teacher answered all the 16 items

    # Score from 0 to 100, as in the calculation tool of the questionnaire:
    # each positive item gives (answer - 1) points, each negative item (5 - answer), out of 64 points in total.
    # An unanswered item enters as an answer of 0. This is not the same as zero points:
    # a positive item then gives -1 point and a negative item 5. Section 5.1 repeats the comparison with other rules
    filled = answers.fillna(0)
    points = (filled[ODD] - 1).sum(axis=1) + (5 - filled[EVEN]).sum(axis=1)
    cuq[name] = dict(score=(points / 64 * 100).values, X=recoded, complete=complete.values)
''')
md("### Table 7. Global usability statistics")
py(r'''
# N, mean, SD, median, lowest and highest score of each assistant
cuq_table = {}
for name, v in cuq.items():
    score = v["score"]
    cuq_table[name] = [len(score), score.mean(), score.std(ddof=1), np.median(score), score.min(), score.max()]

display(pd.DataFrame({k: [n, f"{mean:.1f} ± {sd:.1f}", f"{median + 1e-9:.1f}", f"{low:.1f} – {high:.1f}"] for k, (n, mean, sd, median, low, high) in cuq_table.items()},
                     index=["Participants (N)", "Score (mean ± SD)", "Median", "Range"]))
''')
md(r'''
**From section 2.** One teacher did not answer the questionnaire on the Scaffolded assistant. Three other questionnaires have unanswered items (two Scaffolded, one RAG); the calculation tool of the questionnaire enters an unanswered item as 0. Their scores are in the table, while Cronbach's alpha uses only the complete ones.
''')
py(r'''
# Scores of the complete questionnaires only
done = {k: v["score"][v["complete"]] for k, v in cuq.items()}

# Cronbach's alpha: do the 16 items agree with each other? (complete questionnaires only)
alpha_cuq = {k: cronbach(v["X"].dropna()) for k, v in cuq.items()}

# Why is alpha lower for the RAG assistant? How much the answers vary, and how much the items go together
detail = {}
for name, v in cuq.items():
    correlations = v["X"].dropna().corr().where(~np.eye(16, dtype=bool)).stack()          # all the pairs of different items
    given = v["X"].stack().dropna()                                                        # all the answers given
    detail[name] = [v["X"].dropna().var().mean(), correlations.mean(), 100 * (given >= 4).mean()]

display(pd.DataFrame({k: [f"{alpha_cuq[k]:.3f}", f"{v[0]:.2f}", f"{v[1]:.2f}", f"{v[2]:.1f}"] for k, v in detail.items()},
                     index=["Cronbach's alpha", "mean item variance", "mean correlation between items", "favorable answers, 4 or 5 (%)"]))
''')
md(r'''
### 5.1 Is there a difference between the two assistants?

The same teachers used both assistants, but the questionnaires do not say who wrote them: the link was lost. A paired test is therefore not possible, and the two sets are compared **as if they came from different people** (Welch's t-test). The test is repeated with only the complete questionnaires, with two other tests, and with two other ways of treating the unanswered items.
''')
py(r'''
# Compares two sets of scores as if they came from different people
def compare(rag, scaffolded):
    welch = stats.ttest_ind(rag, scaffolded, equal_var=False)          # the test reported in the article
    ci = welch.confidence_interval(.95)
    student = stats.ttest_ind(rag, scaffolded)                         # two other tests, as a check
    mann_whitney = stats.mannwhitneyu(rag, scaffolded)
    return dict(gap=rag.mean() - scaffolded.mean(), p=welch.pvalue, low=ci.low, high=ci.high, student=student.pvalue, mann_whitney=mann_whitney.pvalue)

# Four ways of treating the unanswered items (recoded answers: 1 = no points, 5 = 4 points)
versions = {
    "all questionnaires (in the article)": {k: v["score"] for k, v in cuq.items()},
    "complete questionnaires only": done,
    "all, mean of the answered items": {k: np.nanmean((v["X"] - 1) / 4 * 100, axis=1) for k, v in cuq.items()},
    "all, unanswered items worth zero points": {k: np.nansum((v["X"] - 1) / 64 * 100, axis=1) for k, v in cuq.items()}}
welch = {name: compare(d["RAG AI"], d["Scaffolded AI"]) for name, d in versions.items()}

rows = [[f"{w['gap']:.1f}", f"[{w['low']:.1f}, {w['high']:.1f}]", f"{w['p']:.2f}", f"{w['student']:.2f}", f"{w['mann_whitney']:.2f}"] for w in welch.values()]
display(pd.DataFrame(rows, index=welch, columns=["RAG - Scaffolded", "95% CI", "Welch p", "Student p", "Mann-Whitney p"]))

# How big is the gap in practice? One step in one answer (for example from 4 to 5) is worth 1 of the 64 points
gap_cuq = welch["all questionnaires (in the article)"]["gap"]
print(f"{gap_cuq:.1f} points of 100 = {gap_cuq * .64:.2f} one-step changes in the answers to the 16 items")
''')
md(r'''
### 5.2 What if the pairs were known?

For a given set of questionnaires, the mean difference does not depend on how they are paired. The p-value of a paired test does: it depends on the **correlation** between the two scores of the same teacher. With a high correlation the difference between the two scores is similar for every teacher, and even a small gap can become significant.

The real correlation is unknown, so the table gives the p-value of the paired t-test for each possible value. There are 20 Scaffolded and 21 RAG questionnaires, so one RAG questionnaire stays without a pair, and it is not known which one: the range covers the 21 cases.
''')
py(r'''
scaffolded, rag = cuq["Scaffolded AI"]["score"], cuq["RAG AI"]["score"]
n_pairs = len(scaffolded)                              # 20 pairs at most
student_t = stats.t(n_pairs - 1)

# One RAG questionnaire stays without a pair, and it is not known which one: 21 cases
left_out = [np.delete(rag, i) for i in range(len(rag))]

# p-value of the paired t-test if the two scores of each teacher had the given correlation.
# The variance of the differences is: variance of RAG + variance of Scaffolded - 2 * correlation * SD of RAG * SD of Scaffolded
def p_paired(rag, correlation):
    gap = rag.mean() - scaffolded.mean()
    variance = rag.var(ddof=1) + scaffolded.var(ddof=1) - 2 * correlation * rag.std(ddof=1) * scaffolded.std(ddof=1)
    return 2 * student_t.sf(abs(gap) / np.sqrt(variance / n_pairs))

rows = {}
for correlation in (-.5, 0, .3, .5, .6, .7, .8, .9):
    p = [p_paired(x, correlation) for x in left_out]
    rows[f"{correlation:.1f}"] = [f"{np.median(p):.2f}", f"{min(p):.3f} to {max(p):.3f}", f"{sum(q < .05 for q in p)} of 21"]
display(pd.DataFrame(rows, index=["p, median of the 21 cases", "p, range", "cases with p < 0.05"]).T.rename_axis("correlation"))

# The same formula solved for the correlation: from which value on is p below 0.05?
def needed_correlation(rag):
    gap = rag.mean() - scaffolded.mean()
    largest_variance = n_pairs * (gap / student_t.ppf(.975))**2
    return (rag.var(ddof=1) + scaffolded.var(ddof=1) - largest_variance) / (2 * rag.std(ddof=1) * scaffolded.std(ddof=1))
threshold = [needed_correlation(x) for x in left_out]
print(f"Correlation needed for p < 0.05: from {min(threshold):.2f} to {max(threshold):.2f}, median {np.median(threshold):.2f}")
print(f"Cases in which it must be above 0.8: {sum(t > .8 for t in threshold)} of 21")
# The size of the gap hardly depends on which questionnaire is left out
gaps_paired = [x.mean() - scaffolded.mean() for x in left_out]
print(f"Gap between the means in the 21 cases: from {min(gaps_paired):.1f} to {max(gaps_paired):.1f} points, median {np.median(gaps_paired):.1f}")
''')
md(r'''
**Reading.** The gap could be significant only if the teachers who scored one assistant high also strongly tended to score the other high: a correlation of about 0.7 in the most favorable of the 21 cases, and above 0.8 in most of them.

### 5.3 Checks that are not in the article

Two more analyses are given here as a check. The article does not report them.

1. **Equivalence test (TOST) as independent samples**, complete questionnaires only. It ignores that the same teachers used both assistants. The result of a paired test depends on how the questionnaires are paired, which is unknown (point 2).
2. **Random pairings.** There are more than 10^19 pairings, so they cannot all be tried: 450,000 are drawn with a fixed seed (0), so every run gives the same numbers. Two paired tests are run on each: the Wilcoxon signed-rank test (are the two assistants different?) and the paired TOST (are they equivalent within 10 points?). A share of pairings is not a probability: random pairings have a correlation of zero on average, while the real one is unknown.

Three cases are shown: all the questionnaires (20 pairs), and only the complete ones, which form 18 or 17 pairs because it is not known whether the incomplete ones come from the same teachers. For the TOST the lowest and highest p-values over **all** pairings are also given: they are always found when the two sets are in the same order or in opposite orders.
''')
py(r'''
from itertools import combinations

# --- 1. TOST as independent samples, with a margin of 10 and of 5 points
u10, u5 = (tost_ind(done["RAG AI"], done["Scaffolded AI"], margin) for margin in (10, 5))          # each: p, difference, 90% CI
print(f"TOST, independent samples: difference {u10[1]:.1f}, 90% CI [{u10[2][0]:.1f}, {u10[2][1]:.1f}]; within 10 points p = {u10[0]:.4f}, within 5 points p = {u5[0]:.2f}; complete questionnaires:", {k: len(v) for k, v in done.items()})

# --- 2. Random pairings
# Paired TOST: one p-value for each row of differences
def paired_tost(d, bound=10):
    n = d.shape[-1]
    t = stats.t(n - 1)
    mean, se = d.mean(axis=-1), d.std(axis=-1, ddof=1) / np.sqrt(n)
    return np.maximum(t.sf((mean + bound) / se), t.cdf((mean - bound) / se))

# Wilcoxon signed-rank test: one p-value for each row. It is the same test as in scipy (checked below),
# written to run on 450,000 rows at once. The differences are in whole points of the 64-point scale
def paired_wilcoxon(d):
    size, points = abs(d), 65
    # how many times each size of difference appears in each row (zeros are left out)
    count = np.bincount((size + points * np.arange(len(d))[:, None]).ravel(), minlength=points * len(d)).reshape(-1, points)
    count[:, 0] = 0
    # rank of each difference; equal sizes share the mean rank
    rank = np.cumsum(count, axis=1) - (count - 1) / 2
    ranks = np.take_along_axis(rank, size, axis=1)
    # sum of the ranks of the positive differences, compared with its expected value
    n = count.sum(axis=1)
    positive = np.where(d > 0, ranks, 0).sum(axis=1)
    se = np.sqrt(n * (n + 1) * (2 * n + 1) / 24 - (count**3 - count).sum(axis=1) / 48)
    return 2 * stats.norm.sf(abs(positive - n * (n + 1) / 4) / se)

def pairings(x, y, n, draws=450_000, seed=0):
    x, y = np.sort(x), np.sort(y)
    # lowest and highest p of the TOST over all the pairings: same order and opposite order, for every choice of n questionnaires
    chosen = np.array(list(combinations(x, n)))
    limits = [paired_tost(a - np.array(b)) for b in combinations(y, n) for a in (chosen, chosen[:, ::-1])]
    # random pairings: every row is one way of pairing the questionnaires. The seed is fixed, so the draws are always the same
    rng = np.random.default_rng(seed)
    a, b = (rng.permuted(np.tile(v, (draws, 1)), axis=1)[:, :n] for v in (x, y))
    d = np.rint((a - b) * .64).astype(int)          # from 100 to 64 points, to have whole numbers
    p_difference, p_equivalence = paired_wilcoxon(d), paired_tost(a - b)
    assert np.allclose(p_difference[:200], stats.wilcoxon(d[:200], axis=1, method="approx").pvalue)          # same as scipy
    mean_correlation = np.mean([np.corrcoef(u, v)[0, 1] for u, v in zip(a[:20_000], b[:20_000])])
    return p_difference, p_equivalence, min(l.min() for l in limits), max(l.max() for l in limits), mean_correlation

rows = []
for name, scores, n in (("all", versions["all questionnaires (in the article)"], 20), ("complete only", done, 18), ("complete only", done, 17)):
    p_difference, p_equivalence, low, high, correlation = pairings(scores["RAG AI"], scores["Scaffolded AI"], n)
    rows.append([name, n, f"{len(p_difference):,}", f"{100 * (p_difference < .05).mean():.3f}%", f"{100 * (p_equivalence < .05).mean():.0f}%", f"{'< 0.0001' if low < .0001 else f'{low:.4f}'} to {high:.3f}", f"{abs(correlation):.2f}"])
display(pd.DataFrame(rows, columns=["questionnaires", "pairs", "random pairings", "difference: Wilcoxon p < 0.05", "equivalence: TOST p < 0.05", "TOST p, limits over all pairings", "mean correlation"]).style.hide(axis="index"))
''')
md(r'''
**Reading.** With random pairs the difference is almost never significant. Equivalence within 10 points depends on how the questionnaires are paired, so the article does not claim it for usability.
''')
# ------------------------------------------------------------------ 5
md(r'''
## 6. Ratings of the activities

40 activities, each scored by the same 10 raters on 8 criteria (1 to 4). Each dimension has two criteria.
''')
py(r'''
# One row for each activity and rater, with the scores of the 8 criteria
r = pd.read_csv(DATA / "expert_ratings.csv")
crit = [str(i) for i in range(1, 9)]
NAMES = {"1": "1. Relation to Objectives", "2": "2. Clarity of Design", "3": "3. Abstraction & Alg.", "4": "4. Decomp. & Patterns",
         "5": "5. Physical Components", "6": "6. Feasibility & Res.", "7": "7. Contextualization", "8": "8. Creativity of Scen."}

# The four dimensions of the rubric, each with two criteria, and the global score (all the criteria)
DIM = {"Pedagogical Quality": ["1", "2"], "Promotion of CT": ["3", "4"], "Technical Feasibility": ["5", "6"], "Creativity & Connection": ["7", "8"]}
ALLDIM = {**DIM, "Global score": crit}

# Rows of Table 5: each dimension followed by its two criteria
ROWS = {}
for dimension, criteria in DIM.items():
    ROWS[dimension] = criteria
    for i in criteria: ROWS[NAMES[i]] = [i]

print("Activities:", r.groupby("condition").activity.nunique()[order].to_dict(), "| scores:", r[crit].size,
      "| missing:", int(r[crit].isna().sum().sum()), "| equal to 0:", int((r[crit] == 0).sum().sum()))
''')
md(r'''
**From section 2.** Three of the 3200 scores are missing and three are 0, outside the 1 to 4 scale. The missing ones are left empty. The zeros are kept as an extra lowest category; the result without them is given below.

### Table 6. Reliability of the rubric and equivalence of the two assistants

The margin of 0.5 points is half the distance between two adjacent levels of the rubric. The table also gives the average difference between two raters scoring the same activity, and the result with a stricter margin.
''')
py(r'''
# --- Reliability
# Cronbach's alpha from the covariances of the available pairs of scores (three scores are missing)
def alpha_pairs(X):
    V = X.cov().values
    k = len(V)
    return k / (k - 1) * (1 - np.trace(V) / V.sum())
alpha_r = {c: alpha_pairs(r[r.condition == c][crit]) for c in order}

# Mean of the ten raters for each activity
by_activity = r.groupby(["condition", "activity"])[crit].mean()

# Spearman-Brown: reliability of a dimension, from the correlation between its two criteria
sb = {}
for dimension, (first, second) in DIM.items():
    q = stats.spearmanr(by_activity[first], by_activity[second])[0]
    sb[dimension] = 2 * q / (1 + q)

rows = [["Cronbach's alpha", c, f"{a:.3f}"] for c, a in alpha_r.items()]
rows.append(["Spearman-Brown", "two criteria of each dimension", f"{min(sb.values()):.3f} to {max(sb.values()):.3f}"])
display(pd.DataFrame(rows, columns=["Metric", "Condition", "Result"]).style.hide(axis="index"))

# Agreement among the raters
def scores_by_rater(criteria):          # one row for each activity, one column for each rater
    return r.assign(q=r[criteria].mean(axis=1)).pivot(index="activity", columns="rater", values="q")
def rater_gap(criteria):                # average absolute difference between two raters scoring the same activity
    v = scores_by_rater(criteria).values
    return np.nanmean(np.concatenate([np.abs(v[:, i] - v[:, j]) for i in range(v.shape[1]) for j in range(i)]))
gap = {k: rater_gap(v) for k, v in DIM.items()}
icc = {k: icc_two_way(scores_by_rater(v)) for k, v in ALLDIM.items()}          # each: one rater, mean of ten raters

# --- Equivalence of the two assistants
# One mean score for each activity: 16 of the RAG assistant and 16 of the Scaffolded one
rag_scores = {k: by_activity.loc["RAG AI"][v].mean(axis=1).values for k, v in ALLDIM.items()}
scaffolded_scores = {k: by_activity.loc["Scaffolded AI"][v].mean(axis=1).values for k, v in ALLDIM.items()}
eq_r = {k: tost_ind(rag_scores[k], scaffolded_scores[k], .5) for k in ALLDIM}                 # each: p, difference, 90% CI
strict = {k: tost_ind(rag_scores[k], scaffolded_scores[k], .35)[0] for k in ALLDIM}          # p with the stricter margin

rows = [[f"{diff:+.2f}", f"[{ci[0]:.2f}, {ci[1]:.2f}]", f"{p:.4f}", f"{strict[k]:.3f}", f"{gap[k]:.2f}" if k in gap else "–", f"{icc[k][0]:.2f}", f"{icc[k][1]:.2f}"] for k, (p, diff, ci) in eq_r.items()]
display(pd.DataFrame(rows, index=eq_r, columns=["RAG - Scaffolded", "90% CI", "Equivalence ±0.5 (p)", "Equivalence ±0.35 (p)", "Mean difference between two raters", "ICC(2,1), one rater", "ICC(2,10), mean of ten"]))
''')
md(r'''
**The activities cannot be linked to the teachers either.** The equivalence test above treats the two sets of 16 activities as independent. As a check, they are paired in the way that is least favorable to equivalence (the highest score of one set with the lowest of the other): if it holds there, it holds for every way of pairing the 16 activities with the other 16. It is not known whether the two sets come from the same teachers.
''')
py(r'''
# The highest score of one assistant is paired with the lowest of the other, and so on:
# the differences vary as much as possible, so equivalence is as hard to support as it can be
worst = {}
for k in ALLDIM:
    differences = np.sort(rag_scores[k])[::-1] - np.sort(scaffolded_scores[k])
    worst[k] = paired_tost(differences, .5)
display(pd.DataFrame({"Equivalence ±0.5, least favorable pairing (p)": {k: f"{p:.3f}" for k, p in worst.items()}}))
''')
md(r'''
### Table 5. Medians and cumulative link mixed model

Median and IQR of the activity means. Model: ordinal logit with modality as fixed effect, activity and rater as crossed random effects, and the human groups as reference. There is no ready-made Python function for this model, so it is programmed in `stats_paper.py` (class `CLMM`), with the same model and the same approximation of the likelihood (Laplace) as the function `clmm` of the R package `ordinal`. The article reports the values computed with that R package; the ones computed here are the same to the second decimal. The R version of the models is in `clmm.R`.
''')
py(r'''
# Fits the ordinal mixed model on the given criteria and gives the three comparisons
def model(d, criteria):
    # one row for each single score
    d = d.melt(id_vars=["condition", "activity", "rater"], value_vars=criteria, value_name="y").dropna(subset=["y"])
    code = lambda v: v.astype("category").cat.codes.values
    fixed = np.column_stack([(d.condition == c).values * 1. for c in order[:2]])          # Scaffolded and RAG; the human groups are the reference
    random = [(code(d.rater), 1), (code(d.activity), 1)]                                  # rater and activity
    m = CLMM(d.y.values, fixed, random).fit()
    return {"Scaf. vs H-H": m.contrast([1, 0]), "RAG vs H-H": m.contrast([0, 1]), "RAG vs Scaf.": m.contrast([-1, 1])}

# How the results are written: odds ratio, 95% confidence interval and significance marks
stars = lambda p: "***" if p < .001 else "**" if p < .01 else "*" if p < .05 else ""
cell = lambda x: f"{x['OR']:.2f} [{x['lo']:.2f}, {x['hi']:.2f}]{stars(x['p'])}"

# One model for each row of the table
clmm = {k: model(r, criteria) for k, criteria in ROWS.items()}

# Median and interquartile range of the activity means: human groups, Scaffolded, RAG
med = {}
for k, criteria in ROWS.items():
    med[k] = []
    for c in ("Human-Human", "Scaffolded AI", "RAG AI"):
        v = by_activity.loc[c][criteria].mean(axis=1)
        med[k] += [np.median(v), stats.iqr(v)]

rows = [[f"{m[0]:.2f} ({m[1]:.2f})", f"{m[2]:.2f} ({m[3]:.2f})", f"{m[4]:.2f} ({m[5]:.2f})", cell(clmm[k]["Scaf. vs H-H"]), cell(clmm[k]["RAG vs H-H"])] for k, m in med.items()]
display(pd.DataFrame(rows, index=med, columns=["H-H", "Scaf.", "RAG", "Scaf. vs H-H, OR [95% CI]", "RAG vs H-H, OR [95% CI]"]))
print("* p < 0.05, ** p < 0.01, *** p < 0.001")
''')
md("### The two assistants compared, and checks on the model")
py(r'''
# The two assistants against each other: the four dimensions and contextualization
shown = [*DIM, NAMES["7"]]
display(pd.DataFrame({"RAG vs Scaf., OR [95% CI]": {k: cell(clmm[k]["RAG vs Scaf."]) for k in shown},
                      "p": {k: f"{clmm[k]['RAG vs Scaf.']['p']:.2f}" for k in shown}}))

# Check 1. The three scores equal to 0 become missing
without_zeros = r.assign(**{c: r[c].replace(0, np.nan) for c in crit})
no_zero = {k: model(without_zeros, criteria) for k, criteria in DIM.items()}

# Check 2. Without the two incomplete activities of the human groups
complete_activities = r[~r.activity.isin(["Act 21", "Act 40"])]
no_incomplete = {k: model(complete_activities, criteria) for k, criteria in DIM.items()}

checks = {"without the zeros": no_zero, "without the two incomplete human activities": no_incomplete}
display(pd.DataFrame({(name, c): {k: cell(x[k][c]) for k in DIM} for name, x in checks.items() for c in ("Scaf. vs H-H", "RAG vs H-H")}))
''')

# ------------------------------------------------------------------ 6
md(r'''
## 7. Comparative questionnaire

Each teacher rated the three modalities from 1 to 5 on seven questions. The p-values of the pairwise tests are multiplied by 3 (Bonferroni, within each question).
''')
md("### Table 4. Comparative questionnaire")
py(r'''
# One row for each question and modality, one column for each teacher (here the pairs are known)
questionnaire = pd.read_csv(DATA / "comparative_questionnaire.csv").set_index(["condition", "question"])
QUESTIONS = ["Interest Context", "Pedagogical Qual.", "Resource Integr.", "Process Fluency", "Overcoming Bl.", "Time Efficiency", "Future Adoption"]
MODALITIES = ("Human-Human", "Scaffolded AI", "RAG AI")          # numbered 0, 1 and 2 below

quest_table, friedman, n_teachers = {}, {}, {}
for name in QUESTIONS:
    # answers to this question: three rows (modalities), one column for each teacher who answered for all three
    v = np.array([questionnaire.loc[(c, name)].values.astype(float) for c in MODALITIES])
    v = v[:, ~np.isnan(v).any(axis=0)]
    n_teachers[name] = v.shape[1]

    # Friedman test: is there any difference among the three modalities? Kendall's W is its effect size
    chi2, friedman[name] = stats.friedmanchisquare(*v)
    W = chi2 / (2 * v.shape[1])

    # Wilcoxon test for each pair of modalities: p multiplied by 3 (Bonferroni) and effect size
    pairs = []
    for a, b in ((0, 1), (1, 2), (0, 2)):          # human/Scaffolded, Scaffolded/RAG, human/RAG
        p = stats.wilcoxon(v[a], v[b], method="approx", correction=True).pvalue
        pairs.append((min(1, 3 * p), rbc_wilcoxon(v[a], v[b])))
    quest_table[name] = dict(med=[f(x) for x in v for f in (np.median, stats.iqr)], chi2=chi2, W=W, pairs=pairs)

rows = []
for name, q in quest_table.items():
    m = q["med"]
    medians = [f"{m[0]:.2f} ({m[1]:.2f})", f"{m[2]:.2f} ({m[3]:.2f})", f"{m[4]:.2f} ({m[5]:.2f})"]
    rows.append(medians + [f"{q['chi2']:.2f}{stars(friedman[name])}", f"{q['W']:.3f}"] + [f"{p:.3f}{stars(p)} ({e[0]:.3f})" for p, e in q["pairs"]])
display(pd.DataFrame(rows, index=quest_table, columns=["H-H", "Scaf.", "RAG", "Friedman χ²", "Kendall's W", "H/S p (RBC)", "S/R p (RBC)", "H/R p (RBC)"]))

# Check: the Friedman p-values corrected together for the seven questions (Holm)
s = pd.Series(friedman).sort_values()
holm = pd.Series(np.maximum.accumulate(np.minimum(1, s.values * np.arange(7, 0, -1))), s.index)
display(pd.DataFrame({"N": n_teachers, "Friedman p": {k: f"{p:.4f}" for k, p in friedman.items()},
                      "Friedman p, Holm over the 7 questions": {k: f"{holm[k]:.3f}" for k in QUESTIONS}}))

# How many teachers preferred each assistant for the integration of resources
_, lower, higher = quest_table["Resource Integr."]["pairs"][1][1]
print(f"Resource integration, RAG against Scaffolded: {higher} teachers rated RAG higher, {lower} lower, {n_teachers['Resource Integr.'] - lower - higher} the same")
''')
md(r'''
**From section 2.** One teacher left a question on student interest unanswered, so N = 20 for that question and 21 for the others.
''')

md(r'''
**Not computed here**, because it does not come from these tables: the observations of the human groups (off-topic conversation in at least six of eight; five of eight tried out the idea with the device), which come from the column `researcher_note` of `sessions.csv`, the examples taken from the chats, and the closing discussion.
''')

nb.metadata.kernelspec = dict(name="python3", display_name="Python 3", language="python")
nbclient.NotebookClient(nb, timeout=600, kernel_name="python3").execute(); nbf.write(nb, "analysis.ipynb")
body, _ = HTMLExporter(template_name="lab").from_notebook_node(nb)
css = "<style>body.jp-Notebook{max-width:1080px;margin:0 auto;padding:24px 16px}.jp-InputArea-editor,.jp-OutputArea-output{overflow-x:auto}.jp-RenderedHTMLCommon table{margin-left:0;font-size:13px}.jp-RenderedHTMLCommon td,.jp-RenderedHTMLCommon th{text-align:left!important}</style>"
body = body.replace("</head>", css + "</head>", 1).replace("<title>Notebook</title>", "<title>From Peer to Co-Pilot: analysis</title>")
open("analysis.html", "w", encoding="utf-8").write(body)
for c in nb.cells:
    if c.cell_type == "code":
        for o in c.outputs: print(o.get("text") or o.get("data", {}).get("text/plain", ""))
