# Cloud Run deployment

Project `eecs-e4764-aiot` hosts `mood-api` and its default Firestore database in
`us-east1`. Revision `mood-api-00003-scw` served 100% of traffic at Phase 3
verification. [Deployed service](https://mood-api-249619932245.us-east1.run.app)

Cloud Build used the root Dockerfile and the dedicated `mood-api-build` account.
Artifact Registry stores the Linux image in `cloud-run-source-deploy`.
Gunicorn runs one worker and four threads, listening on the Cloud Run port
(default 8080). Request-based CPU allocation, 0–2 instances, 1 vCPU, 512 MiB,
concurrency 4, and a 60-second timeout are configured. Track Firestore polling,
builds, image storage, logs and secrets alongside compute costs.

## Identity and updates

The runtime account `mood-api-runtime` uses attached credentials for Firestore.
Its Datastore User grant is scoped to the default database. It can access the
two device secrets through individual Secret Accessor grants. The build account
uses Cloud Run Builder. Keep token values and service-account keys outside the
build context. For future source deployments inspect `gcloud meta list-files-for-upload`
from the repository root and confirm the secret versions.

The organization requires the Invoker IAM check. The service grants
`roles/run.invoker` to `allUsers` so an ESP32 can connect over public HTTPS.
Flask authenticates the device on each event endpoint. The demo pairing uses
`device_A` and `device_B` with `VERIFY_PAIR_PREFIX` unset.

```powershell
gcloud run deploy mood-api --project=eecs-e4764-aiot --region=us-east1 --source=. `
  --service-account=mood-api-runtime@eecs-e4764-aiot.iam.gserviceaccount.com `
  --build-service-account=projects/eecs-e4764-aiot/serviceAccounts/mood-api-build@eecs-e4764-aiot.iam.gserviceaccount.com `
  --set-secrets="DEVICE_A_TOKEN=mood-device-a-token:1,DEVICE_B_TOKEN=mood-device-b-token:1" `
  --ingress=all --invoker-iam-check --allow-unauthenticated --port=8080 `
  --min=0 --max=2 --cpu=1 --memory=512Mi --timeout=60s --concurrency=4 --cpu-throttling
```

## Deployed verification

A tagged revision reused the built image with a unique server-side
`VERIFY_PAIR_PREFIX` and zero normal traffic. HTTPS calls created one Heart and
one Good Mood. Matching retries returned the original IDs, conflicting retries
returned 409, and the paired recipient retrieved and acknowledged both. The
sender received 404 on acknowledgment, repeated acknowledgments succeeded,
and the final isolated inbox was empty. Existing demo records received no writes.

The verification tag was removed. Final HTTPS checks confirmed public health,
401 for an unauthenticated inbox, and successful reads with both demo tokens.
The remaining integration step is to call the API from the physical ESP32s.
