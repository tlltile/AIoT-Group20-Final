# Cloud Run deployment

Project `eecs-e4764-aiot` hosts `mood-api` and its default Firestore database in
`us-east1`. Revision `mood-api-00003-scw` served the initial deployed API validation. [Deployed service](https://mood-api-249619932245.us-east1.run.app)

Cloud Build used the root Dockerfile and the dedicated `mood-api-build` account.
Artifact Registry stores the Linux image in `cloud-run-source-deploy`.
Gunicorn runs one worker and four threads, listening on the Cloud Run port
(default 8080). Request-based CPU allocation, 0–2 instances, 1 vCPU, 512 MiB,
concurrency 4, and a 60-second timeout are configured. Track Firestore polling,
builds, image storage, logs and secrets alongside compute costs.

## Firestore Index

The pending inbox queries the collection-scope `events` index with
`recipient_id ASC`, `status ASC`, and `created_at ASC`. Firestore uses document
ID as the final ascending sort key. The prototype client uses the project
identifier configured in `backend/firestore_service.py`, independently of
the Vertex AI project environment variable.

## Identity and Service Configuration

The runtime account `mood-api-runtime` uses attached credentials for Firestore.
Its Datastore User grant is scoped to the default database. It can access the
two device secrets through individual Secret Accessor grants. The build account
uses Cloud Run Builder. Keep token values and service-account keys outside the
build context. For future source deployments inspect `gcloud meta list-files-for-upload`
from the repository root and confirm the secret versions.

The organization requires the Invoker IAM check. The service grants
`roles/run.invoker` to `allUsers` so an ESP32 can connect over public HTTPS.
Flask authenticates the device on each event and companion endpoint. The course pairing uses
`device_A` and `device_B` with `VERIFY_PAIR_PREFIX` unset.

```powershell
gcloud run deploy mood-api --project=eecs-e4764-aiot --region=us-east1 --source=. `
  --service-account=mood-api-runtime@eecs-e4764-aiot.iam.gserviceaccount.com `
  --build-service-account=projects/eecs-e4764-aiot/serviceAccounts/mood-api-build@eecs-e4764-aiot.iam.gserviceaccount.com `
  --set-secrets="DEVICE_A_TOKEN=mood-device-a-token:1,DEVICE_B_TOKEN=mood-device-b-token:1" `
  --update-env-vars="PET_GEMINI_BACKEND=vertex,PET_GEMINI_MODEL=gemini-3.5-flash-lite,GOOGLE_CLOUD_PROJECT=eecs-e4764-aiot,GOOGLE_CLOUD_LOCATION=global" `
  --ingress=all --invoker-iam-check --allow-unauthenticated --port=8080 `
  --min=0 --max=2 --cpu=1 --memory=512Mi --timeout=60s --concurrency=4 --cpu-throttling
```

## Preliminary Deployment Validation

A tagged revision reused the built image with a unique server-side
`VERIFY_PAIR_PREFIX` and zero normal traffic. HTTPS calls created one Heart and
one Good Mood. Matching retries returned the original IDs, conflicting retries
returned 409, and the paired recipient retrieved and acknowledged both. The
sender received 404 on acknowledgment, repeated acknowledgments succeeded,
and the final isolated inbox was empty. Existing course-pair records received no writes.

After the isolated trials, HTTPS checks confirmed public health, HTTP 401 for an unauthenticated inbox, and successful reads with both provisioned credentials. Subsequent physical observations are recorded in the [prototype validation guide](../firmware/BOARD_TEST.md).

## Shared Companion Integration

Isolated revision `mood-api-00005-kuj` generated a Heart and a Tired Mood
reply using real Vertex AI. A pair of concurrent processor requests for one
Heart produced one revision increment. The tagged checks verified delivery,
request replay and conflict, recipient-only acknowledgment, pet authentication
and matching pet reads for both participants. A separate isolated Flask
test used live Firestore and an injected Gemini timeout to verify the fallback
and confirm that delivery and acknowledgment still worked.

The deployment record identifies revision `mood-api-00006-duv` as the promoted revision with the original
`device_A` / `device_B` pairing. Pre- and post-promotion checks verified
health, authentication, authenticated inbox reads and the shared pet
snapshot using read-only requests. Revision `mood-api-00003-scw` is the
rollback target recorded at the time of validation.

The runtime service account has the project custom role
`moodGeminiPredictor` with only `aiplatform.endpoints.predict`. It uses its
attached ADC for Vertex AI and Firestore. Keep the existing device secrets
and Invoker IAM settings. The pet model and location are configured in the
revision environment.

To validate changes to event delivery, deploy a tagged, zero-traffic
revision with a fresh `VERIFY_PAIR_PREFIX` to isolate the inbox and pet
documents. Verify the original routes plus the authenticated pet endpoints.
Deploy the verified image digest as a second zero-traffic revision, remove
`VERIFY_PAIR_PREFIX`, and check health and authenticated reads before
moving traffic. Keep the prior revision available for rollback.

```powershell
gcloud run services update-traffic mood-api --project=eecs-e4764-aiot --region=us-east1 `
  --to-revisions=mood-api-00003-scw=100
```

The outbox is drained by a device or authenticated test client via authenticated
`POST /pet/process`. The backend needs no always-running instance or
separate worker service. The processor performs one event per request.
[Device API](API.md) · [Measured evaluation](../evaluation/AI_EVALUATION.md)
