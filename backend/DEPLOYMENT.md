# Proposed Cloud Run deployment

Phase 3A prepares the existing two-device API for Linux. All settings and commands
below are for a future approved deployment. Run commands from the repository root.
Source deployment builds the root Dockerfile in Cloud Build and stores its image
in Artifact Registry. Gunicorn loads `backend.app:create_app()` in one worker with
four threads. Cloud Run terminates HTTPS and forwards HTTP to the container on
`PORT` (default 8080). [Cloud Run source deployment](https://docs.cloud.google.com/run/docs/deploying-source-code)

## Prepare the project

1. Use project `eecs-e4764-aiot` and its existing `(default)` Firestore database.
   Choose a supported Cloud Run region near the database after confirming its
   location. Keep builds and the image repository in the selected region where possible.
2. Confirm billing and the Cloud Run, Cloud Build, Artifact Registry, Firestore,
   and Secret Manager APIs. An administrator needs Service Usage Admin or equivalent
   permissions to enable missing APIs. Source deployment may create the regional
   `cloud-run-source-deploy` repository on first use.
3. Attach a dedicated runtime service account, proposed name `mood-api-runtime`.
   Grant `roles/datastore.user` for application reads and transactional writes,
   scoped to the target database where possible. The Firestore client obtains ADC
   from the attached identity. Leave `GOOGLE_APPLICATION_CREDENTIALS` unset.
4. Create two Secret Manager secrets, proposed names `mood-device-a-token` and
   `mood-device-b-token`. Provision independent high-entropy URL-safe values
   following [the device API contract](API.md). Grant the runtime identity
   `roles/secretmanager.secretAccessor` on each secret individually. Bind numeric
   secret versions to `DEVICE_A_TOKEN` and `DEVICE_B_TOKEN` at runtime. Rotate by
   deploying a revision referencing the new versions. Keep values out of build
   arguments, uploaded files and shell history.
5. For source deployment, grant the deployer `roles/run.sourceDeveloper` and
   `roles/serviceusage.serviceUsageConsumer` on the project and
   `roles/iam.serviceAccountUser` on the runtime identity. Grant the actual
   Cloud Build service account `roles/run.builder` on the project. Have an
   authorized administrator approve public invocation and ensure organization
   policy permits it. [Source deployment permissions](https://docs.cloud.google.com/run/docs/deploying-source-code)

## Deploy after approval

Inspect the upload manifest with `gcloud meta list-files-for-upload`. Expect
only the Dockerfile, .dockerignore, backend requirements, and three runtime
Python modules. Both ignore files use allowlists.

The example assumes secret version 1 exists for both devices. Replace the region
placeholder and verify the service account and secret versions first.

```powershell
gcloud run deploy mood-api --project=eecs-e4764-aiot --region=REGION --source=. `
  --service-account=mood-api-runtime@eecs-e4764-aiot.iam.gserviceaccount.com `
  --set-secrets=DEVICE_A_TOKEN=mood-device-a-token:1,DEVICE_B_TOKEN=mood-device-b-token:1 `
  --ingress=all --no-invoker-iam-check --port=8080 `
  --min=0 --max=2 --cpu=1 --memory=512Mi --timeout=60s --concurrency=4 --cpu-throttling
```

Public HTTPS lets an ESP32 reach the service without a Google identity token.
Every event request still requires the device bearer token. The app validates
the token and derives both device identities from its fixed pairing. Only the
health route is public. [Public invocation](https://docs.cloud.google.com/run/docs/authenticating/public)

Scale-to-zero and request-based CPU allocation reduce idle compute charges.
The two-instance setting limits scaling but does not cap the total bill. Monitor
Firestore operations, build and image storage, logging, and Secret Manager usage.
Configure a project budget alert for the course demo.

After deployment, use the service HTTPS URL to verify that `GET /health`
returns 200 and `GET /events` without a bearer token returns 401. Neither check
requires a Firestore operation. Deployed transport and physical device integration
still require verification.
