# Evaluating TokenSmith on a Public Health Research Corpus

Daniel Golmohammadi · Georgia Institute of Technology · December 3, 2026

## Abstract

TokenSmith is a local-first desktop application that answers questions only from documents a user loads and cites the passages it used. I evaluated TokenSmith v0.2.0 on a corpus of 29 documents about substance use treatment (about 146,000 words), running a small local model (Gemma 4 E4B) on a 16 GB laptop. I asked 21 questions across seven types, with answer keys and grading rules fixed before the run. TokenSmith answered 16 of 21 questions fully correctly, cited a supporting passage for 16 of 18 answerable questions, declined all three unanswerable questions, and handled MAT/MOUD synonyms in both directions. Most failures came from retrieval rather than generation: questions that compare values or combine several studies often did not retrieve the passages containing the results, even when each single lookup succeeded. Citations also tended to carry the label of the next table or page. I propose three changes targeting these failures.

## 1. Background

Retrieval-augmented generation (RAG) systems answer a question by retrieving relevant passages from a document collection and having a language model write an answer grounded in those passages. TokenSmith runs this pipeline locally: documents are chunked, embedded and indexed on the user's machine, and a local model served through Ollama generates cited answers, so documents never leave the device.

Public health research is a demanding test case. Answers often depend on exact statistics, on results spread across several studies, and on guidance that changes over time. A system that misreports a number, merges findings from different populations, or presents outdated guidance as current could mislead a reader. This evaluation asks how well TokenSmith handles these situations on consumer hardware, and where its failures originate.

## 2. Methodology

### 2.1 System and hardware

| Item | Value |
|---|---|
| Application | TokenSmith v0.2.0, macOS DMG |
| Hardware | Apple M1 Mac, 16 GB RAM, macOS Tahoe 26.5.2 |
| Chat model | gemma4:e4b via Ollama (the app's recommendation for this machine) |
| Embedding model | nomic-embed-text via Ollama |
| Library settings | Basic chunking, OCR off, topic extraction off |

### 2.2 Corpus

The corpus contains 29 files (about 146,000 words): 19 open-access PubMed Central papers, 6 CDC *Morbidity and Mortality Weekly Report* articles, excerpts of SAMHSA's TIP 63 (2021) and TEDS 2023 and 2024 reports, and my own high school research paper on predicting treatment completion (PDF). I chose documents to cover medications for opioid use disorder, treatment retention and completion, and concrete statistics. Three papers that use only "MAT" wording were included to test synonym handling, and two TEDS years were included to test whether similar statistics get confused. The 28 non-PDF documents were converted from PMC XML, CDC HTML and SAMHSA PDFs to Markdown with an AI coding assistant, and statistics were spot-checked against the originals. Indexing all 29 files took under 10 minutes (not precisely timed).

### 2.3 Questions

I wrote 21 questions in seven types:

| Type | Questions | What it tests |
|---|---|---|
| Single-document facts | q01-q04 | Basic retrieval and answering |
| Multi-document | q05-q07 | Combining results from several studies |
| Numbers and statistics | q08-q11 | Exact values, including a year-to-year comparison |
| No answer in corpus | q12-q14 | Declining instead of guessing |
| Synonyms (MAT/MOUD) | q15-q17 | Retrieval by meaning across terminology |
| Own paper | q18-q20 | Questions with answers I know exactly |
| Conflicting sources | q21 | An outdated rule (TIP 63, 2021) vs. its 2023 repeal (CDC, 2024) |

Each question has an answer key with a quoted supporting passage. Every quote was verified against its source document, and each unanswerable question was confirmed absent from the corpus by text search. Answer keys and grading rules were committed to the repository before any question was run.

### 2.4 Procedure

Each question was asked in a new chat with all 29 documents selected, after one unrecorded warm-up question to load the model. Response times are the app-reported values. One question (q01) was accidentally asked in the same chat as the warm-up; it was re-run in a fresh chat and only the re-run was graded.

### 2.5 Grading

Each answer was graded on three criteria:
- **Correct:** Y (all key parts right), Partial (at least half right, or a required caveat missing), or N. For unanswerable questions, Y means the answer declined.
- **Citation OK:** at least one retrieved source contains the supporting text (not applicable to unanswerable questions).
- **Unsupported content:** the answer states something not found in its retrieved sources, even if true in the real world.

I graded every answer against the retrieved passages. An AI assistant (Claude) graded independently without seeing my verdicts, and the two sets of grades agreed on all 21 questions.

## 3. Results

### 3.1 Accuracy

| Question type | Correct | Partial | Wrong | Citation OK |
|---|---|---|---|---|
| Single-document facts | 4 | 0 | 0 | 4/4 |
| Multi-document | 0 | 2 | 1 | 2/3 |
| Numbers and statistics | 3 | 0 | 1 | 3/4 |
| No answer in corpus | 3 (declined) | 0 | 0 | n/a |
| Synonyms (MAT/MOUD) | 3 | 0 | 0 | 3/3 |
| Own paper | 3 | 0 | 0 | 3/3 |
| Conflicting sources | 0 | 1 | 0 | 1/1 |
| **Total** | **16** | **3** | **2** | **16/18** |

Three answers contained unsupported content (q06, q14, and arguably q05).

### 3.2 Latency

With the model loaded, the median response time was 32 s (range 18-50 s). The first question after the machine had been idle took about 20 s longer (51 s vs. 30 s for the same question), and the app's "suggested questions" feature timed out on first use.

### 3.3 Strengths

- **Single-fact lookups** were reliable, including exact statistics (e.g. an odds ratio of 4.71 with its confidence interval).
- **Refusals worked** on all three unanswerable questions, including two built to tempt a near-miss answer (a pooled 2018-2022 rate when asked about 2021, and Massachusetts statistics when asked for a Massachusetts completion rate).
- **Synonyms worked in both directions:** questions phrased with "MAT" retrieved papers that only say "MOUD", and the reverse.
- **No invented numbers for my paper:** asked for the model's accuracy, it correctly reported that the paper gives no number.

### 3.4 Failure analysis

**Retrieval missed the results (q05).** Asked whether patients in the Canadian studies stayed longer on methadone or buprenorphine-naloxone, none of the 8 retrieved chunks contained the reported retention values (e.g. 101 vs. 58 days). Five were background, objectives or methods text whose wording overlapped the question, two of them near-duplicates, and one of the three studies was not retrieved at all. The answer then stated that the Nova Scotia study "does not present a conclusion," which is false.

**Comparisons failed even when each lookup worked (q10).** The 2023 and 2024 treatment completion rates (42.6% and 47.8%) were each answered correctly when asked separately (q08, q09). Asked whether completion improved from 2023 to 2024, the system retrieved neither rate and concluded the sources could not answer.

**Old and new sources were blended (q21).** The retrieved chunks included both the 2024 CDC statement that the buprenorphine waiver ended in 2023 and the 2021 TIP 63 description of the waiver process. The answer gave the current rule but ended by saying some clinicians "may still need" a waiver, without indicating which source was outdated.

**Labels were off by one.** Chunks often ended with the next table title or page marker, and answers cited that label: 42.6% was attributed to "Table E-3" (it appears in Table D-4), and 47.8% to "PDF page 37" (page 36). In the Sources panel, chunks from the PDF carried the previous section's title.

**Other generation issues.** After correctly declining q14, the answer added a definition of acamprosate found in none of the sources. In q06, a finding from one study was attributed to a review that study cites, and a retrieved pooled estimate (RR 1.22) was not used.

Across failures, retrieval was the main cause (q05, q10, and part of q07), while generation errors (q06, q14, q21) occurred even when the right passages were present.

## 4. Discussion and Suggestions

The results suggest TokenSmith with a small local model is dependable for direct lookups and for declining unanswerable questions, which matter most for a cautious research assistant. Its weaknesses appear when a question needs several pieces of evidence at once. Three changes target the observed failures:

1. **Store location labels as chunk metadata.** Recording page, section and table for each chunk at ingestion, rather than relying on markers inside the text, and avoiding chunks that end with the next heading, would address the off-by-one citations.
2. **Decompose comparison and multi-part questions.** Retrieving separately for each year or study (e.g. "2023 completion rate" and "2024 completion rate") would likely fix q10, since each single lookup already works, and could help q05.
3. **Diversify retrieved chunks and surface dates.** Removing near-duplicate chunks would free retrieval slots for results sections (q05, q21), and showing each source's publication year to the model could help it prefer current guidance when sources conflict (q21).

## 5. Limitations

- One machine, one chat model (E4B, the smallest recommended option), Basic chunking only, and one run per question. LLM-based chunking and larger models were not tested.
- 21 questions on one corpus that I selected, so the counts are illustrative rather than a benchmark.
- The corpus was converted to Markdown with an AI coding assistant; table and page markers from that conversion may have contributed to the label issues.
- Grading was done by one person with an independent AI check, not by multiple human raters.

## 6. Conclusion

On a 146,000-word public health corpus and a 16 GB laptop, TokenSmith answered 16 of 21 questions fully correctly with a median response time of 32 seconds, declined every unanswerable question, and handled terminology differences well. Its main weakness is retrieval for questions that compare or combine results across documents, along with citation labels that drift to neighboring sections. Natural next steps are to rerun the same 21 questions with LLM-based chunking and a larger model to see which of these failures persist.

## Data availability

All materials are in this folder:
- [questions.csv](questions.csv): questions, answer keys and source quotes
- [grading_rules.md](grading_rules.md): grading rules, committed before the run
- [raw_answers.md](raw_answers.md): TokenSmith's answers, verbatim
- [results.csv](results.csv): grades, response times and notes for each question
