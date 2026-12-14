# Deploy the final Cloud Run backend

The keychain backend uses the entry point `api` in [backend/demo/main.py](demo/main.py), deployed as a Cloud Run Python 3.12 HTTP function. Run the PowerShell commands from the repository root with an account authorized for a separate reproduction project. The backend uses the Firebase Admin SDK for Firestore and the Google Gen AI SDK for Vertex AI. The pinned direct dependencies are in [backend/demo/requirements.txt](demo/requirements.txt).

## Set up a separate project and Firestore database

Use a billed Google Cloud project with Firebase enabled and the Google Cloud and Firebase CLIs installed. Authenticate the CLIs for that project. Cloud Build and Artifact Registry must be available for source builds, and the deploying identity must be allowed to deploy the service and attach its runtime service account.

```powershell
$project = 'replace-with-your-gcp-project'
$region = 'us-central1'
$database = 'ldr-shared-pet-repro'
$service = 'ldrsharedpet-demo-repro'
$runtime = "ldr-pet-runtime@$project.iam.gserviceaccount.com"
$model = 'gemini-3.5-flash-lite'

gcloud services enable run.googleapis.com cloudbuild.googleapis.com artifactregistry.googleapis.com firestore.googleapis.com firebaserules.googleapis.com aiplatform.googleapis.com --project=$project
gcloud firestore databases create --database=$database --location=$region --type=firestore-native --project=$project
gcloud iam service-accounts create ldr-pet-runtime --project=$project
gcloud projects add-iam-policy-binding $project --member="serviceAccount:$runtime" --role=roles/datastore.user
gcloud projects add-iam-policy-binding $project --member="serviceAccount:$runtime" --role=roles/aiplatform.user
```

Apply the [deny-by-default rules](demo/firestore.rules) and [composite events index](demo/firestore.indexes.json) to the named database. The following temporary Firebase configuration names only that database. Wait for the index to become ready before polling.

```powershell
$firestoreConfig = @{
    firestore = @(@{ database = $database; rules = 'demo/firestore.rules'; indexes = 'demo/firestore.indexes.json' })
}
$firestoreConfig | ConvertTo-Json -Depth 5 | Set-Content -Encoding ascii backend/firebase.deploy.local
firebase deploy --config backend/firebase.deploy.local --project $project --only "firestore:$database"
```

The Cloud Run service account supplies Application Default Credentials for the Admin SDK and Vertex AI. Keep service-account keys and credentials out of the source tree. Firestore rules govern client access, while the Admin SDK uses the runtime’s IAM permissions.

## Deploy and set the endpoint

Deploy in stub mode to check the installation. The keychains use the generated Cloud Run HTTPS URL with `/api` appended. They send application credentials, so the endpoint must accept invocation without a Google IAM token. When using the [optional PC test client](../simulator/README.md), choose a service URL that begins with `https://ldrsharedpet-demo-` and ends in `.run.app` to match its host guard.

```powershell
$deployArgs = @(
    'run', 'deploy', $service, "--project=$project", "--region=$region",
    '--source=backend/demo', '--function=api', '--base-image=python312',
    "--service-account=$runtime", '--allow-unauthenticated', '--ingress=all',
    '--timeout=60s', '--memory=512Mi', '--min=0', '--max=2',
    "--set-env-vars=FIRESTORE_DATABASE_ID=$database,GEMINI_MODEL=$model,GEMINI_STUB=1,GOOGLE_CLOUD_LOCATION=global"
)
gcloud @deployArgs
$serviceUrl = gcloud run services describe $service --region=$region --project=$project --format='value(status.url)'
$apiUrl = $serviceUrl.TrimEnd('/') + '/api'
curl.exe -i "$apiUrl/poll"
```

The last command should return HTTP 401 with JSON `{"error":"missing credentials"}`. It tests application routing and authentication. The runtime options are listed in [the environment template](demo/.env.example). The named `FIRESTORE_DATABASE_ID` is required outside the emulator. The Gemini model choice is configurable for the reproduction project. The demo used `gemini-3.5-flash-lite` with `GOOGLE_CLOUD_LOCATION=global`.

## Register the pair and enable live Gemini

Copy [pair.example.json](tools/pair.example.json) to the ignored `backend/tools/pair.json`. Set its project and database to the values above. Use distinct `ldr-demo-` IDs, and generate separate random tokens for A and B. For example, run the following locally for each token and place its output only in the private manifest and the matching device configuration.

```powershell
.\.venv\Scripts\python.exe -c "import secrets; print(secrets.token_urlsafe(32))"
```

In a deployment shell with provisioning access to the isolated database:

```powershell
gcloud auth application-default login
.\.venv\Scripts\python.exe backend/tools/register_pair.py --create-demo-from backend/tools/pair.json --project $project --database $database
```

The registration command requires `FIRESTORE_EMULATOR_HOST` to be unset. It atomically creates the pair and both users, and it fails if any ID already exists. Firestore stores the token hashes. Configure both Feathers using the [shared firmware guide](../firmware/README.md). Give each Feather its own registered `DEVICE_ID` and `DEVICE_TOKEN`, and set `PARTNER_ID` to the other Feather’s ID. Use the same `$apiUrl` for both Feathers with no trailing slash.

For a PC-assisted test, follow the [optional PC test client setup](../simulator/README.md) to assign the registered test peer’s credentials to the console.

After stub validation, enable live inference on the reproduction service:

```powershell
gcloud run services update $service --project=$project --region=$region --update-env-vars=GEMINI_STUB=0
```

With both devices out of Space Mode, a fresh mood or check-in can invoke Vertex AI and create a companion event. The [dual-keychain walkthrough](../docs/INTEGRATION_GUIDE.md#reproduce-the-earlier-feather-v2-integration-build) gives the client sequence. See [HTTP and storage behavior](API.md).

## Local Docker smoke check

The repository-root [Dockerfile](../Dockerfile) packages the same Python 3.12 handler, pinned dependencies, and prompt used in the Cloud Run source deployment. From the repository root:

```powershell
docker build -t ldr-shared-pet .
docker run --rm -p 127.0.0.1:8080:8080 -e GEMINI_STUB=1 ldr-shared-pet
```

In a second terminal, use `curl.exe -i http://127.0.0.1:8080/api/poll`. Expect HTTP 401 and `{"error":"missing credentials"}`. This check needs no device identity, cloud credentials, or database access. Stop the container before starting the Firestore emulator, which also uses port 8080.

## Offline regression checks

These commands target a synthetic `demo-ldr` project on loopback. Use Python 3.12, the Firebase CLI, and a Java runtime supported by the Firestore emulator. The first Firebase startup may download an emulator. Use a dedicated test shell with no live cloud environment settings. From the repository root, set up the Functions emulator’s expected `venv` and dummy ADC:

```powershell
py -3.12 -m venv backend/demo/venv
.\backend\demo\venv\Scripts\python.exe -m pip install -r backend/demo/requirements.txt
Copy-Item backend/tools/adc.example.json backend/tools/adc.json
@('GEMINI_MODEL=stub','GEMINI_STUB=1') | Set-Content -Encoding ascii backend/demo/.env.local
$env:GOOGLE_APPLICATION_CREDENTIALS = (Resolve-Path backend/tools/adc.json).Path
$env:GOOGLE_CLOUD_PROJECT = 'demo-ldr'
$env:GCLOUD_PROJECT = 'demo-ldr'
$env:FIRESTORE_EMULATOR_HOST = '127.0.0.1:8080'
$env:GEMINI_MODEL = 'stub'
$env:GEMINI_STUB = '1'
$env:NO_PROXY = 'localhost,127.0.0.1'
$env:NO_GRPC_PROXY = 'localhost,127.0.0.1'
$env:PYTHONDONTWRITEBYTECODE = '1'
```

In that shell launch both existing suites through Firebase. Run `regression` for seven unittest cases, including the final network module with a simulated board. Run `existing` for the synthetic two-client smoke checks. Both use disposable synthetic data and the Gemini stub.

```powershell
firebase emulators:exec --config backend/firebase.json --project demo-ldr --only firestore,functions "backend\demo\venv\Scripts\python.exe -B backend\tools\check_local_integration.py regression"
firebase emulators:exec --config backend/firebase.json --project demo-ldr --only firestore,functions "backend\demo\venv\Scripts\python.exe -B backend\tools\check_local_integration.py existing"
```

Cloud configuration references. [Cloud Run source deployment](https://docs.cloud.google.com/run/docs/deploy-functions) · [Firebase CLI multi-database configuration](https://firebase.google.com/docs/cli) · [Firestore rules deployment](https://firebase.google.com/docs/rules/manage-deploy) · [Gemini model configuration](https://docs.cloud.google.com/gemini/platform/models/gemini/3-5-flash-lite)
