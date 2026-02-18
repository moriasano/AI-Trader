# AI Trader — Glossary

Short definitions for terms used in the app and docs. Useful if you're not deep in finance.

---

| Term | Meaning |
|------|--------|
| **Put** | A bet that the stock price will **go down** (or stay below a target). In the app, we suggest "PUT" when the model thinks price is more likely to fall. |
| **Call** | A bet that the stock price will **go up** (or reach above a target). In the app, we suggest "CALL" when the model thinks price is more likely to rise. |
| **Strike** | The **price level** we're betting the stock will reach (or stay above/below) by the end of the prediction period. Stored as `suggested_strike`; displayed on cards (e.g. "$150 PUT 75%"). |
| **Confidence** | The model's **probability** (0–100%). Currently = probability the **direction** is correct (call vs put). Future: can be P(hit strike). |
| **Horizon** | How far out we're predicting (e.g. 1 week, 1 month). In the app: 1d, 1w, 2w, 1mo. Acts as the de facto "expiry" for the bet. (2mo/3mo removed for now; legacy rows may still have them.) |
| **Entry** | The **stock price when the prediction was created** (last close on or before that date). Shown on cards as "Entry: $X.XX". |
| **Updated / Today's Update** | A **new prediction from today** for the same expiry: strike from today's close + remaining trading days; direction/confidence from the model at the nearest supported horizon. Shown in the "Updated" bubble on cards. |
| **Resolved** | A prediction whose end date has passed; we compare outcome to the prediction and mark it ✓ (correct) or ✗ (wrong). |
| **Best Trade** | Tab where you add symbols to a watchlist; "Get Best" suggests top 3 per timeframe by confidence; you click "Track" to add a suggestion to your Predictions. |

---

*When you add a term that users or agents will see often, add it here.*
