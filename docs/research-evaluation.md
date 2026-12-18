# Detection and evaluation

## Running an analysis

Select an imported dataset under **Datasets**, open **Overview**, and choose **Run analysis**. The backend persists the run, its configuration and its findings. **Transactions** shows the record, risk band and evidence. **Suspicious Accounts** ranks accounts using the highest transaction score touching each account. **Pattern Detection** shows evidence counts and **Risk Analytics** shows the model comparison when labels support it.

The included CSV, [synthetic-detection-sample.csv](../demo/synthetic-detection-sample.csv), is reproducible using [generate_detection_sample.py](../demo/generate_detection_sample.py). The generator plants ordinary and intentionally suspicious activity with synthetic labels. Account identifiers and transaction values are fictional. Start with clean labels and the default mapping. Benchmark accuracy on this sample reflects the planted patterns.

## Detection and score

- Isolation Forest uses chronological amount, recent sender count, time gap, currency-specific flow, and counterparty features. For the operational run, it fits the selected dataset once at least 12 transactions are present. The raw Isolation Forest score uses the library convention where lower means more unusual. Feature differences from the reference median describe the transaction profile. [Isolation Forest API](https://scikit-learn.org/stable/modules/generated/sklearn.ensemble.IsolationForest.html)
- A directed NetworkX multigraph stores account relationships and transfer IDs. Strongly connected groups describe topology. Evidence for a circular transfer requires a path of two to four edges with strictly increasing timestamps within the configured window. Path search examines up to 48 predecessor records and retains the 32 most recent incoming records per account and currency. These bounds can omit paths in dense networks. [NetworkX multigraph documentation](https://networkx.org/documentation/stable/reference/classes/multidigraph.html)
- Default thresholds use at least six sends in 15 minutes for bursts, a 60-minute window with 25% amount tolerance for rapid movement, a 48-hour circular-flow window, and eight observed counterparties for connectivity. The repetition rule looks at three similar payments within 24 hours, together with the sender's prior behavior. The unusual-amount rule compares log amounts against prior sender and currency history. Review the threshold configuration when choosing an experiment.
- A signal contributes its strength multiplied by its method weight. The defaults are 0.45 for ML, 0.68 for graph and 0.58 for rules. The strongest weighted signal in each evidence family contributes to the fused score, so rapid movement and a circular path do not contribute twice to the flow family. The final score is the rounded result of 100 multiplied by one minus the product of the remaining fractions across evidence families. Scores express review priority. Prototype bands are 0–29 low, 30–69 medium, and 70–100 high.
- The optional JSON body for `POST /api/analysis/{dataset_id}/run` exposes the weights, risk bands, seeded model settings and detection thresholds. Start an experiment with a fixed configuration and keep the configuration with its results. The interactive FastAPI schema describes the allowed values. Runs interrupted for over 30 minutes can be retried from the workspace.

## Evaluation protocol

The first approximately 70% of chronologically ordered transfers is the training period. The split is moved forward to keep equal timestamps together. The earlier period fits the evaluation Isolation Forest and Random Forest. Feature histories and graph rules may use transfers observed before the transaction under evaluation, including earlier events from the later period. They never use later events or test labels. Rule-only, graph-only, Isolation Forest and hybrid baselines use the same labeled holdout subset. Random Forest evaluation requires at least five earlier labels per class. Held-out metrics require at least two later labels per class. The operational Isolation Forest fit and the holdout evaluation are separate.

### Public benchmark selection

Use IBM's synthetic AML CSV release for the public benchmark. The publisher documents transaction-level laundering labels and the CDLA-Sharing-1.0 license for the data. The repository itself uses Apache-2.0. [IBM AML-Data](https://github.com/IBM/AML-Data) · [Publisher-linked Kaggle distribution](https://www.kaggle.com/datasets/ealtman2019/ibm-transactions-for-anti-money-laundering-aml) · [Data license](https://spdx.org/licenses/CDLA-Sharing-1.0.html)

For the HI-Small transaction layout, build sender and receiver identifiers from each bank and account pair. Map Amount Paid together with Payment Currency, retain Payment Format, and map Is Laundering as the research label. Normalize timestamps to the supported ISO format. The release can exceed prototype upload limits. For a bounded study, define and document a contiguous timestamp range and its dataset version, then preserve its natural class distribution. See the measured public cohorts below. [HI-Small transaction schema](https://huggingface.co/datasets/eexzzm/IBM-Transactions-for-Anti-Money-Laundering-HI-Small-Trans/viewer/default/train)

## Measured synthetic run


Default configuration. 138 transactions, 96 earlier rows, and 42 labeled holdout rows. The full run flagged 66 transactions for review.

| Method | Accuracy | Precision | Recall | F1 | FPR | FNR | TN / FP / FN / TP |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | --- |
| Rules | 76.2% | 100.0% | 28.6% | 44.4% | 0.0% | 71.4% | 28 / 0 / 10 / 4 |
| Isolation Forest | 90.5% | 100.0% | 71.4% | 83.3% | 0.0% | 28.6% | 28 / 0 / 4 / 10 |
| Graph | 31.0% | 5.9% | 7.1% | 6.5% | 57.1% | 92.9% | 12 / 16 / 13 / 1 |
| Hybrid | 52.4% | 38.5% | 71.4% | 50.0% | 57.1% | 28.6% | 12 / 16 / 4 / 10 |
| Random Forest | 78.6% | 100.0% | 35.7% | 52.6% | 0.0% | 64.3% | 28 / 0 / 9 / 5 |

## Measured public IBM benchmark

The publisher's **HI-Small_Trans.csv** was read in two bounded byte ranges. Each cohort uses the first 45,000 complete records at the start of the range. The quarter cohort starts at byte 118,916,070. Records within each cohort were ordered chronologically before splitting. The reader distinguishes the two original `Account` columns by their source and destination positions, builds identifiers with their bank IDs, preserves the paid currency, and treats timestamps without an offset as UTC for ordering. The exact configurations, input checksums and aggregate results are saved locally. [IBM data license and source](https://github.com/IBM/AML-Data) · [Publisher distribution](https://www.kaggle.com/datasets/ealtman2019/ibm-transactions-for-anti-money-laundering-aml)

The prefix cohort has 2 positive labels across 45,000 transactions. It did not have enough positives in the later period for a supported classification comparison. The quarter cohort has 22 positives across 45,000 transactions. It yielded 31,972 earlier rows and 13,028 labeled holdout rows, including 11 positive examples.

| Method | True positives | False positives | Precision | Recall | False-positive rate |
| --- | ---: | ---: | ---: | ---: | ---: |
| Rules | 0 | 1,413 | 0.00% | 0.00% | 10.86% |
| Isolation Forest | 0 | 1,334 | 0.00% | 0.00% | 10.25% |
| Graph | 3 | 1,422 | 0.21% | 27.27% | 10.92% |
| Hybrid | 3 | 1,745 | 0.17% | 27.27% | 13.41% |
| Random Forest | 0 | 4 | 0.00% | 0.00% | 0.03% |

In this fixed cohort the hybrid matched the graph detector's recall and generated 323 additional false positives. These outcomes motivate improving feature design and choosing thresholds on a separate validation period before evaluating another holdout. The dataset is publicly released synthetic research data, and the small number of positive holdout records limits conclusions.

[Prefix cohort measured output](research-evaluation-ibm.json) · [Quarter cohort measured output](research-evaluation-ibm-quarter.json)

To reproduce from the local ignored cache, run these commands from the project root. Omit `--cached` to fetch the corresponding bounded range from the publisher.

```powershell
.\.venv\Scripts\python.exe demo\benchmark_ibm.py --cached
.\.venv\Scripts\python.exe demo\benchmark_ibm.py --cohort quarter --cached
```
## Subsequent threshold experiment

The earlier quarter-file cohort was used for development, stopping before the previously published quarter-cohort holdout. The 31,972 development rows were split chronologically. The later development validation period had 9,094 rows and 2 positive labels. Thresholds from 30 to 70 were compared on that validation period. Threshold 65 retained the one true positive captured by threshold 30 and reduced validation false positives from 1,080 to 844.

The threshold was selected before looking at the independent test cohort. The test uses the first 45,000 complete records from a new bounded byte range beginning halfway through the publisher file, at byte 237,832,141. The experiment preserves the original distribution, sorts records by time and requires the test records to occur after the development cutoff. The model was refit using only development records. Both hybrid thresholds were evaluated on the same test cohort and shared the same fitted model. The holdout contained 21 positive labels.

| Method | True positives | False positives | Recall | False-positive rate |
| --- | ---: | ---: | ---: | ---: |
| Hybrid threshold 30 | 6 | 6,827 | 28.57% | 15.18% |
| Hybrid threshold 65 | 3 | 4,984 | 14.29% | 11.08% |
| Graph-only baseline | 5 | 5,321 | 23.81% | 11.83% |

Threshold 65 reduced false alerts by 1,843 and missed three additional positive cases compared with threshold 30. The result did not support promoting the threshold to the application. Limited labeled positives in both validation and evaluation increase uncertainty.

[Full threshold experiment output](research-evaluation-ibm-tuning.json). Reproduce it from the cached publisher cohorts using `..\.venv\Scripts\python.exe` from a subdirectory or the following project-root command:

```powershell
.\.venv\Scripts\python.exe demo\tune_ibm_threshold.py --cached
```



## Account linkage baseline

This baseline checks whether the current maximum-linked-transfer score identifies accounts that sent or received at least one synthetic transfer labeled positive inside the scored window. This definition measures transfer linkage. Neither source supplies independently adjudicated account labels or distinguishes account roles. The following counts therefore measure the proxy and cannot establish account-level performance on independently labeled data.

The bundled demo uses its full operational run of 138 transfers and 23 accounts. The IBM evaluation uses the same chronological protocol and retained cohorts as the threshold experiment above. Its operational scoring model is fitted on 31,972 earlier transactions. Only the later 45,000 transfers contribute labels and account scores, covering 36,140 accounts. There are 14 proxy-positive accounts in the demo and 37 in the IBM test. Both use the current default thresholds.

| Cohort | Flagged account band | TP | FP | FN | TN | Precision | Recall |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Bundled demo | Medium or high (30+) | 11 | 9 | 3 | 0 | 55.00% | 78.57% |
| Bundled demo | High (70+) | 2 | 0 | 12 | 9 | 100.00% | 14.29% |
| IBM chronological holdout | Medium or high (30+) | 14 | 5,173 | 23 | 30,930 | 0.27% | 37.84% |
| IBM chronological holdout | High (70+) | 6 | 2,550 | 31 | 33,553 | 0.23% | 16.22% |

The high-risk IBM cutoff has 92.86% raw accuracy with 31 of 37 proxy-positive accounts missed. Evaluate precision and recall together against the 80% target. No baseline cutoff meets both targets.



## High Risk account evidence requirement

New runs keep the same Medium-or-High review membership and reserve the High band for accounts with a linked transfer that reaches the configured high threshold after removing high connectivity and evidence that does not name the account. A transfer that does not meet this condition is capped just below the high threshold for that account. The saved transaction score and transaction flags are unchanged. Older runs retain their saved policy. The account risk drawer identifies the policy, thresholds and supporting transfer.

On the same previously evaluated IBM 45,000-transfer synthetic window, the High account linkage precision changed from 6/2,556 (0.23%) to 4/34 (11.76%). High recall changed from 6/37 (16.22%) to 4/37 (10.81%). False high flags moved from 2,550 to 30. Medium-or-High review membership retained its 14 hits and 5,173 other flagged accounts. The earlier quarter-file holdout had zero correct High flags under either policy, with false high flags falling from 805 to 380. The bundled demo retained both correct High flags and its 11 Medium-or-High hits. This is a retrospective comparison on synthetic transfer linkage. The results do not verify performance on independently labeled accounts or meet the 80% target.



## Supervised AI review ranking

The candidate combines the percentile rank of the Hybrid score with the percentile rank of a supervised Random Forest score at equal weight. The forest learns from labeled transactions in the earlier chronological window using the existing behavioral features. The comparison uses the top 5% of labeled transactions at the same review budget for both rankings. Earlier transactions used for training are excluded from the AI priority results. The ranking represents review order within the batch.

A saved run publishes separate AI review scores only if the later window has at least five positive and five negative labels, at least 80% label coverage, and the model improves both average precision and the number of positives found at equal review budget. Training also requires at least five labels of each class. Transaction flags and account risk thresholds remain the existing Hybrid policy.

| Synthetic IBM test window | Transfers | Positive labels | Review budget | Hybrid hits | AI ranking hits | Hybrid average precision | AI ranking average precision |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Quarter-file historical comparison | 13,028 | 11 | 652 | 0 | 3 | 0.118% | 1.037% |
| Half-file historical comparison | 45,000 | 21 | 2,250 | 1 | 2 | 0.054% | 0.103% |
| Fresh three-quarter-file test | 45,000 | 47 | 2,250 | 2 | 3 | 0.106% | 0.149% |

The fresh window starts at publisher file byte 356748212. The retained CSV slice has SHA-256 `ea3cba9e82706219d089a1d9294bc19d8a3d8c6714beb9cc6722db1e00f0534f`. All three comparisons used 31,972 earlier rows from the same quarter-file training window. The fixed blend and review budget were specified before running the fresh slice. The 5% budget is an experiment parameter and does not represent an operational alert threshold. Reproduce with `.\.venv\Scripts\python.exe demo\benchmark_ai_priority.py` after retaining the three publisher CSV ranges in `data/research`.

Fresh-window precision increased from 0.089% to 0.133% and recall from 4.26% to 6.38%. This research result measures transactions in synthetic data. Separate account labels, representative industry data and independent validation are needed before an operational deployment. [NIST AI RMF measurement guidance](https://airc.nist.gov/airmf-resources/playbook/measure/)
