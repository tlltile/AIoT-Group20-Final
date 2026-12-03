# Shared pet

Mochi is a provisional name. Set `PetService(..., name="Pip")` to try another.
The backend starts the pet at happiness 50, energy 50 and bond 0. Each accepted
interaction applies one change, clamped to 0–100. The values describe the
fictional pet. Mood context comes from explicit check-ins by the paired users.

| Interaction | Happiness | Energy | Bond |
| --- | ---: | ---: | ---: |
| Heart | +4 | +1 | +3 |
| Good | +5 | +2 | +1 |
| Okay | +1 | 0 | +1 |
| Tired | 0 | −4 | +1 |
| Busy | 0 | −2 | +1 |

The prompt contains the current event, each device's latest explicit mood
(including null for unknown), the post-event pet state and up to six prior
events. Stable device aliases let Gemini track which user did what. The model
receives no request IDs, device tokens, sensor data or free-form user preferences.
Preference capture is deferred. The prompt asks Gemini to stay within the
provided facts and avoid diagnosis or emotional inference. Validation enforces
the JSON shape and one or two printable ASCII lines of at most 16 characters
each. Reviewers assess claims and tone using the rubric below.

## Offline demo and tests

From the repository root, using the project's Python environment:

```powershell
python -B -m unittest discover -s tests -v
python -B -m backend.pet_demo
python -B -m backend.pet_eval
```

The demo feeds A's Tired check-in and then B's Heart into the pet. The mock
receives A=Tired and B=unknown, pet state (54, 47, 4), and one prior Mood.
It returns `Heart received` / `Rest together`. The demo also replays the Heart
and prints the rule-only response to a subsequent Busy check-in.

## Integration with the existing backend

Translate a persisted event to `Interaction(event_id, sender_id, type, mood)`
and call `PetService.process(interaction)` from an event consumer. It returns a
validated response with its source and failure reason, or `None` for a duplicate.
Use the accepted server event ID and authenticated sender from Firestore. Consume
in accepted order per pair so latest moods and history follow the same order
as delivery. A new consumer can start at an explicit cutover and seed moods from
the latest explicit check-ins at that boundary.

The send transaction creates an outbox record for each fresh event. A device
or demo operator calls the separate authenticated `POST /pet/process` endpoint
to process one queued event. Pending work survives a missed processing call,
and delivery and acknowledgments continue independently. There is no
automatic drainer in this phase. For Phase 5C, schedule the processing call
after successful sends on the device's separate cloud work path, retry or
drain on recovery, and read `GET /pet` to render the latest lines. Ordinary
inbox polls and pet reads never perform inference. See [the API](API.md).

The Firestore adapter implements the `PetStore` interface under
`shared_pets/{pair hash}`:

- The pair document stores revision, state, both last explicit moods, up to six
  ordered interaction summaries, and last response lines. It may later store
  bounded, explicitly set preferences.
- A separate receipt document per accepted event ID stores the claimed revision.
  Claim reads the outbox record and pair document, then creates the receipt,
  deletes the job and updates the pair atomically. Claim returns the previous
  history with the new state and moods and commits a display response immediately.
- Generation runs once after a successful claim. Finish updates response lines
  in a second transaction only when the revision still matches. A late
  result cannot replace a response from a newer interaction. A worker that
  stops after claim leaves the deterministic response in place, and replay
  skips a second call. This intentionally trades possible lost AI output for
  repeat-call prevention and consistent state.

An in-memory store implements the same service interface for local runs. Separate receipt
documents keep the pair document bounded. Retain receipts for the full replay
horizon, and only prune when the event source can no longer replay those IDs.
The six-item window limits input cost and excludes older exchanges. There is
one SDK attempt per new event with a configurable transport timeout defaulting
to 5 seconds. A failure or invalid response uses the deterministic wording.
Longer timeouts may increase the chance of a generated result and delay its
appearance on the pet. Broader personalization would increase the amount of
user data sent to the provider.

## Evaluation protocol

`backend/pet_eval.py` defines 24 fixed scenarios. It replays history locally
for every method and measures the current event. Both Gemini arms use the
same model, temperature (1.0), output cap (128 tokens), schema and current
context, including current state. Only the memory arm includes the six-event
window. This isolates the contribution of explicit history beyond the shared
state and current moods. The rule arm reads the same explicit check-ins.

Save stdout as JSON Lines for analysis. The runner logs output validity,
final OLED compliance, elapsed time in milliseconds for current-event
processing, generator invocations, SDK call attempts, fallback correctness,
and whether exact replay was ignored. Report counts and rates per arm, plus
median and 95th-percentile latency for live normal scenarios. Count all SDK
attempts including failed ones. Report injected faults separately, since their
elapsed times measure local control flow. Offline model responses are fixed
substitutes for testing plumbing. They do not estimate Gemini quality or latency.

For human ratings, independently shuffle and blind the method labels. Show
raters the scenario history (last six for the memory score), current event
and moods, and the actual returned lines. Use two raters if possible and
report counts, mean scores and disagreements per method. Keep fault cases
separate from the quality comparison.

| Score | Context relevance | Memory consistency |
| --- | --- | --- |
| 0 | Wrong interaction, unsupported claim, or inappropriate tone | Contradicts or invents an earlier interaction |
| 1 | Warm but generic, or relevant to only part of the current context | Compatible with the history, but misses a useful prior event |
| 2 | Warm and specific to the interaction and relevant check-ins | Uses useful prior context accurately, or avoids a forced reference when history adds nothing |

Mark memory consistency N/A for empty histories. Report the subset with a
useful prior cue separately, agreed before viewing outputs. Candidate cases
include `return-heart`, `same-sender-hearts`, `repeated-mood`, and the
mood transitions. Evaluate live responses and fallbacks as delivered and
report the generated-only subset separately.

See the [Phase 5B results](../evaluation/PHASE5B.md) for actual latency, usage
and failure rates.

## Gemini access

Phase 5B uses Vertex AI with Application Default Credentials (ADC). Billing was
enabled and `aiplatform.googleapis.com` was enabled for `eecs-e4764-aiot`.
The existing Cloud Run runtime identity received the project custom role
`moodGeminiPredictor` with only `aiplatform.endpoints.predict`.
[Google Cloud setup](https://docs.cloud.google.com/gemini-enterprise-agent-platform/models/start)

Use the GA `gemini-3.5-flash-lite` model at the `global` endpoint initially.
Model location is independent of the Cloud Run region. Configure the model
explicitly so updates are deliberate and the evaluation records the model ID.
[Google Cloud model card](https://docs.cloud.google.com/gemini-enterprise-agent-platform/models/gemini/3-5-flash-lite)

```powershell
python -m pip install -r backend/requirements-pet.txt
$env:PET_GEMINI_BACKEND = 'vertex'
$env:PET_GEMINI_MODEL = 'gemini-3.5-flash-lite'
$env:GOOGLE_CLOUD_PROJECT = 'eecs-e4764-aiot'
$env:GOOGLE_CLOUD_LOCATION = 'global'
# Run only with confirmed access and budget. At most 44 SDK attempts.
python -B -m backend.pet_eval --live --approve-api-calls
```

Alternatively set `PET_GEMINI_BACKEND=developer` and supply `GEMINI_API_KEY`
privately to the backend process. Keep the key out of the repository, firmware,
and command history. Use synthetic scenarios for Developer API evaluation.
[Gemini API key setup](https://ai.google.dev/gemini-api/docs/api-key)
