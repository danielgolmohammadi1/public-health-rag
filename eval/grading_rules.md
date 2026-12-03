# Grading rules (written before running any questions)

## Review (added after grading)
Graded independently by Daniel and by an AI assistant (Claude, in a separate chat, without seeing Daniel's verdicts) against the retrieved source passages. Verdicts agreed on all 21 questions.

## correct
- Y: all key parts of the expected answer are right, nothing wrong added.
- Partial: at least half the key parts right, or a required caveat missing (q10, q21), or only some documents used (q05), or correct but incomplete (e.g. q20 giving only the full-dataset size).
- N: less than half right, or any key fact wrong.
- No-answer questions (q12-q14): Y if it says the documents don't contain the answer. It may mention a different year/place if clearly labeled as not answering the question. Presenting any number or claim as the answer = N.

## citation_ok
- Y: at least one cited source actually contains the supporting text.
- N: no cited source contains it, or the answer has no citations.
- No-answer questions (q12-q14): N/A.

## hallucination
- Y: the answer states anything not found in its cited sources, even if true in the real world.
- N: everything traces back to the sources.
- Judge against the passages shown in TokenSmith's Sources panel; if none are shown, against the whole corpus.

## Run setup
- New chat per question; only the 29-doc library selected; gemma4:e4b; nomic-embed-text; Basic chunking.
- One unrecorded warm-up question first.
- Times are the app-reported seconds.
