# Candidate comparison on development data

python evaluation/compare_candidates.py      # writes results/candidates.md and candidates.json

Development data: the 1,200 records labeled for v1 (test v1 + pilot v1, codebook v1.0, one stand-in reader each).
Both sets were scored with v1.0 and their errors were read, so they are development data now. The fresh v2 test
set is never touched here.

Partitions: 5 folds, grouped by text template (lowercased text with digits, amounts and punctuation removed), so
repeated template texts never sit on both sides of a split. Every candidate is scored on the same folds.

1200 labeled records (600 reviews, 600 chats), 1027 distinct templates, 5 grouped folds.

Precision / recall per cell (positives in brackets in the first row). Bold = misses 90% / 80%.

| Candidate | review payment_stuck | review home_navigation | review cashback_missing | review cashback_rules | chat payment_stuck | chat home_navigation | chat cashback_missing | chat cashback_rules | Unresolved |
|---|---|---|---|---|---|---|---|---|---|
| rules v1.0 (1.0.0) | **100% / 62% (13)** | 97% / 94% (34) | 100% / 90% (10) | 100% / 96% (27) | **100% / 43% (30)** | 100% / 86% (14) | 95% / 91% (22) | 100% / 100% (10) | review 0% · chat 0% |
| rules v1.1 (1.1.0) | 100% / 100% (13) | 97% / 100% (34) | 100% / 100% (10) | 100% / 100% (27) | 100% / 97% (30) | 100% / 100% (14) | 96% / 100% (22) | 100% / 100% (10) | review 2% · chat 2% |
| TF-IDF + logistic, abstaining | **86% / 46% (13)** | **83% / 56% (34)** | **100% / 40% (10)** | **92% / 41% (27)** | **87% / 90% (30)** | 100% / 86% (14) | **91% / 45% (22)** | **100% / 30% (10)** | review 7% · chat 5% |
| hybrid: rules v1.1 + TF-IDF positives | 93% / 100% (13) | **89% / 100% (34)** | 100% / 100% (10) | 96% / 100% (27) | **88% / 97% (30)** | 100% / 100% (14) | 96% / 100% (22) | 100% / 100% (10) | review 8% · chat 7% |

TF-IDF thresholds chosen per fold (inner CV): payment_stuck 0.42–0.97; home_navigation 0.74–0.86; cashback_missing 0.88–0.99; cashback_rules 0.87–0.99

## Decision

Rules v1.1 are kept and locked for the fresh test. From the table: the TF-IDF model (about 960 training records per fold, 10-34 positives per topic and source) misses a target in 7 of 8 cells, with recall of 30-56% in six of them, and abstains on 5-7% of records that the audit budget would have to absorb. The hybrid adds no true positives over rules v1.1 on these records and pulls precision below 90% in two cells. Rules v1.1's own row is optimistic because v1.1 was written after reading these errors; the claim therefore rests on the fresh v2 test, not on this table. An LLM candidate was not run: it would need a fixed model and prompt, a measured per-run cost and an offline demo strategy, and it is justified only if the simpler candidates fail on fresh data.
