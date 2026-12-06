# Preliminary AI Response Evaluation

This controlled scenario experiment evaluates the companion independently of final two-device integration.

On December 3, 2026, the runner exercised 24 synthetic scenarios with a
rule baseline and two Gemini variants. Vertex AI ran `gemini-3.5-flash-lite`
at `global` through ADC. The paired model requests shared generation settings
and current context. The memory arm received up to six prior events.

| Method | Live calls | Valid model outputs | OLED-safe final lines | Median / p95 latency | Fallbacks |
| --- | ---: | ---: | ---: | ---: | ---: |
| Rules | 0 | — | 22/22 | — | 0 |
| Gemini without history | 22 | 21/22 | 22/22 | 729 / 1,321 ms | 1 |
| Gemini with history | 22 | 21/22 | 22/22 | 737 / 887 ms | 1 |

This table covers the 22 normal scenarios per arm. Latency is client-side
processing time, with nearest-rank p95. Calls ran sequentially in fixed arm
order, which can affect latency. Both live fallbacks followed invalid output.
The two fault scenarios per Gemini arm were injected locally. All four returned
the expected fallback and made zero API calls. Every exact replay was ignored.

The 44 live requests reported 12,282 prompt tokens and 1,040 output tokens
including any reasoning. At the conservative published global rates of
$0.54 and $4.50 per million tokens, respectively, estimated model inference
cost was **$0.0113** for the evaluation. This estimate excludes separate integration checks and
other cloud services. [Cloud pricing](https://cloud.google.com/model-garden/pricing)

For the return-Heart case, Gemini without history said `Hello friends!` /
`Mochi is here!`. With history it said `Hello to you` / `both from Mochi!`.
Neither response explicitly acknowledges the earlier Heart. These examples
and the objective metrics do not establish a response-quality improvement.

[Raw JSON Lines](ai_eval_live.jsonl) preserves text, dispositions, token counts
and timing. The human-rating protocol uses the [blinded worksheet](ai_eval_blinded.csv)
and the [rating rubric](../backend/PET_AI.md#evaluation-protocol). The analyst
retains the [method key](ai_eval_rating_key.csv) until scoring is complete. No human scores were collected.
