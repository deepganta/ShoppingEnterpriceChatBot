# A to Z Chatbot — Full Deployment Guide

This file is a complete record of every step taken to deploy this project,
from a running local app to a containerized service on Azure Kubernetes Service (AKS).
Every command is documented with what it does, why we ran it, and where to run it.

---

## The Big Picture — What We Are Building

```
Your Laptop
  │
  ├── Docker builds the app into an image
  │
  └── Pushes image to Azure Container Registry (ACR)
                │
                └── AKS cluster pulls the image
                        │
                        ├── Node 1  ──▶  atoz-chatbot pod (your FastAPI app)
                        └── Node 2  ──▶  failover + system pods
                                │
                        ┌───────┼───────────────┐
                        ▼       ▼               ▼
                   Azure OpenAI  Azure AI Search  Azure Content Safety
                   (LLM calls)   (RAG/policies)   (guardrails)
```

**Where each command runs:** Everything runs in your local Terminal unless stated otherwise.
You never SSH into Azure VMs directly — `kubectl` and `az` handle everything remotely.

---

## Step 1 — Prerequisites (one-time setup on your Mac)

**What:** Install the tools needed to talk to Azure and Docker from your terminal.
**Why:** Without the Azure CLI you cannot create or manage cloud resources from your laptop.

```bash
# Install Azure CLI via Homebrew
brew install azure-cli

# Verify it installed correctly
az --version

# Log in to your Azure account (opens a browser window to sign in)
az login

# Confirm which account and subscription is active
az account show

# If you have multiple Azure subscriptions, list them and pick the right one
az account list --output table
az account set --subscription "<subscription-name-or-id>"

# Install CLI extensions needed for this project
az extension add --name ml               # Azure AI Foundry (for Cohere rerank)
az extension add --name aks-preview      # Unlocks newer AKS features
```

---

## Step 2 — Register Azure Resource Providers (one-time per subscription)

**What:** Tell your Azure subscription that you want to use Container Registry and Kubernetes.
**Why:** Azure disables many services by default on new subscriptions to prevent accidental usage
and billing. You must explicitly register each service before you can create resources in it.
This is a one-time action per subscription — you never need to do it again.

**Error you will see if you skip this:**
`The subscription is not registered to use namespace 'Microsoft.ContainerRegistry'`

```bash
# Register Container Registry support
az provider register --namespace Microsoft.ContainerRegistry --wait
# The --wait flag blocks until registration completes (1-2 minutes)

# Register Kubernetes (AKS) support
az provider register --namespace Microsoft.ContainerService --wait

# Verify both are registered (should show "Registered")
az provider show --namespace Microsoft.ContainerRegistry --query registrationState
az provider show --namespace Microsoft.ContainerService --query registrationState
```

---

## Step 3 — Build and Test the Docker Image Locally

**What:** Build the chatbot into a Docker container and verify it works on your laptop
before touching any cloud infrastructure.
**Why:** Always prove the container works locally first. If it breaks in the cloud,
you know the issue is deployment/config, not the app itself.

**What Docker does here:**
- Reads the `Dockerfile` in the project root
- Installs Python 3.11 slim, copies the codebase, installs pip dependencies
- Creates a non-root user (`appuser`) for security
- Sets up an entrypoint that seeds the SQLite database on first start, then launches uvicorn

```bash
# Build the image (tags it as atoz-chatbot:local)
docker compose build
# Takes ~60-90 seconds on first build; subsequent builds use cached layers

# Start the container in the background (-d = detached mode)
docker compose up -d
# Docker reads docker-compose.yml, loads your .env file automatically,
# mounts a named volume for the SQLite database, and starts the container

# Check the container is running and healthy
docker compose ps

# Hit the health endpoint to confirm the API started correctly
curl http://localhost:8000/health
# Expected: {"status":"ok","pipeline":"ready"}

# Full end-to-end smoke test — get a token then send a chat message
TOKEN=$(curl -s -X POST http://localhost:8000/auth/login \
  -H "Content-Type: application/json" \
  -d '{"email":"alice@example.com","password":"password123"}' \
  | python3 -c "import sys,json; print(json.load(sys.stdin)['token'])")

curl -s -X POST http://localhost:8000/chat \
  -H "Content-Type: application/json" \
  -H "Authorization: Bearer $TOKEN" \
  -d '{"message":"show me my orders","history":[]}' | python3 -m json.tool

# View live container logs
docker compose logs -f chatbot

# Stop the container (named volume is preserved — database survives)
docker compose down

# Stop and delete everything including the database volume (full reset)
docker compose down --volumes
```

---

## Step 4 — Create Azure Container Registry (ACR)

**What:** Create a private Docker registry in Azure to store your container image.
**Why:** AKS needs to pull your image from somewhere. You cannot point AKS at
`atoz-chatbot:local` on your laptop — it needs an image stored in a registry it
can reach over the internet. ACR is Azure's private registry service.

**SKU choice — Basic:**
ACR has three tiers: Basic (~$0.17/day), Standard, and Premium.
Basic is sufficient for this stage — it supports push/pull and AKS integration.
Upgrade to Standard for production (more storage, webhooks, reliability SLAs).

```bash
# Create the registry
# --name       : Registry name. Also becomes the URL prefix: <YOUR-REGISTRY>.azurecr.io
# --resource-group : Which Azure resource group to put it in
# --sku        : Basic for dev, Standard for production
az acr create \
  --name <YOUR-REGISTRY> \
  --resource-group <YOUR-RESOURCE-GROUP> \
  --sku Basic

# Confirm the registry was created and get its URL
az acr show --name <YOUR-REGISTRY> --query loginServer --output tsv
# Expected output: <YOUR-REGISTRY>.azurecr.io

# Authenticate your local Docker to the registry
# This stores a temporary credential so docker push/pull work
az acr login --name <YOUR-REGISTRY>

# Tag the local image with the registry URL and a version number
# Format: <registry-url>/<image-name>:<version-tag>
docker tag atoz-chatbot:local <YOUR-REGISTRY>.azurecr.io/atoz-chatbot:v1

# Push the image to the registry
docker push <YOUR-REGISTRY>.azurecr.io/atoz-chatbot:v1
# Each layer of the image is uploaded separately — you see progress per layer

# Verify the image is in the registry
az acr repository list --name <YOUR-REGISTRY> --output table
az acr repository show-tags --name <YOUR-REGISTRY> --repository atoz-chatbot --output table

# Future: upgrade SKU when moving to production
az acr update --name <YOUR-REGISTRY> --sku Standard
```

---

## Step 5 — Create the AKS Cluster

**What:** Provision a Kubernetes cluster in Azure — the platform that will run your container.
**Why:** Kubernetes manages where your container runs, restarts it if it crashes,
handles scaling, and provides a stable endpoint to reach your app.

**What each flag means:**

| Flag | Value | Meaning |
|---|---|---|
| `--name` | `<YOUR-CLUSTER-NAME>` | Name of your cluster |
| `--resource-group` | `<YOUR-RESOURCE-GROUP>` | Which resource group to create it in |
| `--node-count` | `2` | Start with 2 VMs (nodes). Both are active — not one idle. Node 2 runs system pods and acts as failover. |
| `--node-vm-size` | `Standard_D2s_v3` | VM spec per node: 2 vCPUs, 7 GB RAM. Chosen because it is available in Sweden Central with no quota restrictions. |
| `--enable-cluster-autoscaler` | — | Allow Azure to add/remove VMs automatically based on load |
| `--min-count` | `2` | Never go below 2 nodes (high availability baseline) |
| `--max-count` | `10` | Scale up to 10 nodes under heavy load, scale back down when quiet |
| `--attach-acr` | `<YOUR-REGISTRY>` | Grants the cluster the `AcrPull` role on your registry — it can pull images without a password |
| `--generate-ssh-keys` | — | Creates an SSH key pair saved to `~/.ssh/`. Used as an emergency backdoor to log directly into a node for debugging. In normal use you never need it — you talk to the cluster through `kubectl`. |

**What Azure creates behind the scenes:**
1. A managed Kubernetes control plane (Azure manages this for free — it's the brain)
2. 2 worker VMs in your subscription (these are the machines that run your app)
3. A second resource group `MC_<YOUR-RESOURCE-GROUP>_<YOUR-CLUSTER-NAME>_*` to hold the underlying VMs, disks, and networking — Azure manages this automatically

**Note on VM availability:** `Standard_B2s` (burstable, cheapest) is not available for AKS
in Sweden Central. `Standard_D2s_v3` is the next cheapest option and is fully available.
Checked with: `az vm list-skus --location <YOUR-REGION> --size Standard_D --output table`

```bash
az aks create \
  --name <YOUR-CLUSTER-NAME> \
  --resource-group <YOUR-RESOURCE-GROUP> \
  --node-count 2 \
  --node-vm-size Standard_D2s_v3 \
  --enable-cluster-autoscaler \
  --min-count 2 \
  --max-count 10 \
  --attach-acr <YOUR-REGISTRY> \
  --generate-ssh-keys
# Takes 3-5 minutes. Azure provisions the control plane and worker VMs.
```

---

## Step 6 — Connect kubectl to the Cluster

**What:** Download the cluster credentials to your laptop so `kubectl` commands
talk to your AKS cluster.
**Why:** `kubectl` is the CLI for Kubernetes. It needs to know the address of your
cluster and a certificate to prove it is you. This command fetches both and saves
them to `~/.kube/config` on your machine.

```bash
az aks get-credentials \
  --name <YOUR-CLUSTER-NAME> \
  --resource-group <YOUR-RESOURCE-GROUP>

# Verify your terminal is now connected to the cluster
kubectl get nodes
# Expected: 2 nodes with status Ready
```

---

## Step 7 — Deploy to AKS

**What:** Create the Kubernetes resources that run your container on the cluster.
**Why:** Pushing an image to ACR does not automatically run it. You need to tell
Kubernetes what to run, how many copies, what environment variables to use, and
how to expose it to the internet. That is done via YAML manifest files in `k8s/`.

```bash
# Package all .env values as a Kubernetes Secret
# Kubernetes injects these as environment variables into your pod at runtime
kubectl create secret generic atoz-chatbot-secrets \
  --from-env-file=.env

# Apply the Kubernetes manifests (deployment + service + ingress)
kubectl apply -f k8s/

# Watch the deployment roll out
kubectl rollout status deployment/atoz-chatbot

# Check that pods are running
kubectl get pods

# Get the public IP address assigned to your service
kubectl get services
```

---

## Step 8 — Pushing a Code Update (re-deploy)

**What:** When you change the app code, rebuild the image, push a new version, and
tell Kubernetes to do a rolling update — it replaces pods one at a time so there is
no downtime.

```bash
# Rebuild locally
docker compose build

# Tag with the next version number
docker tag atoz-chatbot:local <YOUR-REGISTRY>.azurecr.io/atoz-chatbot:v2

# Push to registry
docker push <YOUR-REGISTRY>.azurecr.io/atoz-chatbot:v2

# Tell AKS to use the new image (rolling update — zero downtime)
kubectl set image deployment/atoz-chatbot \
  chatbot=<YOUR-REGISTRY>.azurecr.io/atoz-chatbot:v2

# Watch the rollout
kubectl rollout status deployment/atoz-chatbot

# If something goes wrong, roll back to the previous version instantly
kubectl rollout undo deployment/atoz-chatbot
```

---

## Step 9 — Enable Autoscaling After Cluster Creation

**What:** If the cluster was created without autoscaling flags, enable it after the fact.
**Why:** Autoscaling adds and removes VMs automatically.
- **Cluster Autoscaler** — adds/removes nodes (VMs) when pods can't be scheduled
- **HPA (Horizontal Pod Autoscaler)** — adds/removes pods when CPU/memory is high

```bash
# Enable cluster autoscaler on an existing cluster
az aks update \
  --name <YOUR-CLUSTER-NAME> \
  --resource-group <YOUR-RESOURCE-GROUP> \
  --enable-cluster-autoscaler \
  --min-count 2 \
  --max-count 10

# Add HPA for the chatbot deployment (scale pods when CPU > 70%)
kubectl autoscale deployment atoz-chatbot \
  --cpu-percent=70 \
  --min=2 \
  --max=10
```

---

## Useful Day-to-Day Commands

```bash
# --- Checking cluster state ---
kubectl get nodes                          # list nodes and their status
kubectl get pods                           # list running pods
kubectl get pods -o wide                   # with node placement and IP
kubectl get services                       # list services and public IPs
kubectl describe pod <pod-name>            # full detail + recent events (use for debugging)

# --- Logs ---
kubectl logs <pod-name>                    # current logs
kubectl logs <pod-name> --previous         # logs from a crashed/restarted pod
kubectl logs <pod-name> -f                 # stream live logs

# --- Debugging ---
kubectl exec -it <pod-name> -- /bin/sh     # open a shell inside the pod

# --- Secrets ---
kubectl get secrets                        # list secrets
kubectl delete secret atoz-chatbot-secrets # delete (then recreate after .env changes)

# --- ACR ---
az acr list --output table                 # list registries
az acr repository list --name <YOUR-REGISTRY>  # list images
az acr repository show-tags \
  --name <YOUR-REGISTRY> \
  --repository atoz-chatbot \
  --output table                           # list image versions

# --- AKS cluster management ---
az aks stop --name <YOUR-CLUSTER-NAME> \
  --resource-group <YOUR-RESOURCE-GROUP>       # pause cluster (stops VM billing)
az aks start --name <YOUR-CLUSTER-NAME> \
  --resource-group <YOUR-RESOURCE-GROUP>       # resume cluster
az aks delete --name <YOUR-CLUSTER-NAME> \
  --resource-group <YOUR-RESOURCE-GROUP> --yes # delete cluster entirely
```

---

## Resource Reference

| Resource | Name | Type | Location |
|---|---|---|---|
| Resource group | `<YOUR-RESOURCE-GROUP>` | Resource Group | Sweden Central |
| Container registry | `<YOUR-REGISTRY>` | ACR Basic | Sweden Central |
| Registry login server | `<YOUR-REGISTRY>.azurecr.io` | URL | — |
| AKS cluster | `<YOUR-CLUSTER-NAME>` | AKS | Sweden Central |
| Node VM size | `Standard_D2s_v3` | 2 vCPU / 7 GB RAM | — |
| Node count | min 2 / max 10 | Autoscaler range | — |
| Docker image | `atoz-chatbot` | — | — |
| Current image version | `v1` | — | — |

---

## How the Two Scaling Systems Work Together

```
Traffic increases
      │
      ▼
HPA detects CPU > 70% on existing pods
      │
      ▼
HPA adds more pods to spread the load
      │
      ▼
Existing nodes run out of capacity (no room for new pods)
      │
      ▼
Cluster Autoscaler adds a new VM node
      │
      ▼
New pod gets scheduled on the new node

Traffic drops
      │
      ▼
HPA removes pods  →  node becomes empty
      │
      ▼
Cluster Autoscaler removes the empty VM  →  billing stops for that VM
```

---

## Error Log — Every Error Encountered and How It Was Fixed

This section records every problem hit during deployment in the order they appeared.
Each entry explains what the error means, why it happens, and exactly what fixed it.

---

### Error 1 — `Standard_B2s` VM not available for AKS in Sweden Central

**When it happened:** Step 5 — creating the AKS cluster.

**The error:**
```
The selected VM size 'Standard_B2s' is not available in location '<YOUR-REGION>'
for the selected subscription. Consider choosing a different VM size or a
different location.
```

**Why this happens:**
`Standard_B2s` is Azure's cheapest burstable VM, but it is not available for AKS
node pools in every region. The SKU exists in Sweden Central for regular VMs,
but AKS has additional placement constraints based on availability zones and
managed disk types. Not every VM family passes those constraints in every region.

**How we found the fix:**
Listed all VMs in the `Standard_D` family available in Sweden Central:
```bash
az vm list-skus \
  --location <YOUR-REGION> \
  --size Standard_D \
  --output table
```
Output confirmed `Standard_D2s_v3` has no restrictions for the node pool use case.

**Fix:** Changed `--node-vm-size` from `Standard_B2s` to `Standard_D2s_v3`.
`Standard_D2s_v3` gives 2 vCPUs and 7 GB RAM — slightly larger than `Standard_B2s`
(2 vCPU, 4 GB RAM) and fully available in Sweden Central.

---

### Error 2 — Azure resource provider not registered

**When it happened:** Step 4 — creating the Azure Container Registry.

**The error:**
```
The subscription is not registered to use namespace 'Microsoft.ContainerRegistry'.
```

**Why this happens:**
New Azure subscriptions have many resource providers disabled by default.
This is intentional — Microsoft does not activate services you have not asked for,
to prevent accidental usage and billing. Before you can create an ACR or an AKS
cluster for the first time on a subscription, you must explicitly register the
relevant namespaces. This is a one-time action per subscription.

**Fix:**
```bash
az provider register --namespace Microsoft.ContainerRegistry --wait
az provider register --namespace Microsoft.ContainerService --wait
```
The `--wait` flag blocks the terminal until registration completes (1–2 minutes).

---

### Error 3 — `ImagePullBackOff` — platform architecture mismatch (ARM64 vs AMD64)

**When it happened:** Step 7 — after applying k8s manifests, pods showed `ImagePullBackOff`.

**The error (from `kubectl describe pod <pod-name>`):**
```
Failed to pull image "<YOUR-REGISTRY>.azurecr.io/atoz-chatbot:v1":
no match for platform in manifest: not found
```
A misleading `401 Unauthorized` also appeared from the registry, which caused
initial confusion and led us to check ACR auth first.

**Why this happens:**
The Mac used for development has Apple Silicon (M-series chip), which uses ARM64
CPU architecture. When you run `docker build` on an Apple Silicon Mac, Docker
builds an ARM64 image by default — that image only runs on ARM64 machines.

AKS node pools use Intel/AMD CPUs (AMD64 / x86_64). When AKS tried to pull the
ARM64 image, the container runtime rejected it because the architectures do not match.

The `401 Unauthorized` appeared alongside it because `docker buildx --push` needs
registry credentials at build time. Running `az acr login --name <YOUR-REGISTRY>` first
cleared that part.

**Fix:**
Rebuild the image explicitly targeting AMD64 and push directly to the registry:
```bash
docker buildx build \
  --platform linux/amd64 \
  -t <YOUR-REGISTRY>.azurecr.io/atoz-chatbot:v1 \
  --push \
  .
```

| Flag | Meaning |
|---|---|
| `buildx build` | Use Docker's cross-compilation builder (supports multi-arch) |
| `--platform linux/amd64` | Force the output image to AMD64 regardless of host CPU |
| `--push` | Push directly to the registry — do not load into local Docker |

After this, `ImagePullBackOff` disappeared and pods moved to `Running` state.

---

### Error 4 — `CrashLoopBackOff` — container starts then crashes immediately

**When it happened:** After Error 3 was fixed, pods progressed to `Running`
then crashed repeatedly.

**What the pod status looked like:**
```
NAME                            READY   STATUS             RESTARTS   AGE
atoz-chatbot-98d779695-m64pl    0/1     Running            0          16s
atoz-chatbot-98d779695-m64pl    0/1     Error              0          20s
atoz-chatbot-98d779695-m64pl    0/1     CrashLoopBackOff   1          26s
```

**What `CrashLoopBackOff` means:**
The image pulled successfully. The container started. But the application process
exited with a non-zero exit code within seconds. Kubernetes restarted it, it crashed
again, and so Kubernetes entered back-off — waiting longer between each retry to
avoid thrashing the node.

**How to diagnose — always run these first:**
```bash
# Logs from the most recent crash
kubectl logs <pod-name>

# Logs from the previous crash (often more informative when the pod has already restarted)
kubectl logs <pod-name> --previous

# Full event timeline for the pod
kubectl describe pod <pod-name>
```

**Common causes for a FastAPI app in AKS:**

| Cause | What you see in the logs | Fix |
|---|---|---|
| Missing `SECRET_KEY` | `RuntimeError: SECRET_KEY must be configured before starting the API.` | Add SECRET_KEY to the k8s secret |
| Missing Azure OpenAI key | `openai.AuthenticationError` or `KeyError` on startup | Add AZURE_OPENAI_API_KEY to the secret |
| Wrong DB path in container | `FileNotFoundError: database/ecommerce.db` | Check CHATBOT_DB_PATH; entrypoint should init DB automatically |
| Static files dir missing | `RuntimeError: Directory 'frontend' does not exist` | Ensure `frontend/` is COPY'd in the Dockerfile |
| Module import error | `ModuleNotFoundError` or `ImportError` | Missing package in requirements.txt, or wrong Python path |
| Port binding failure | `[ERROR] Can't connect to UNIX socket` | Verify APP_PORT matches `containerPort` in deployment.yaml |

**Fix — if an env var is missing from the secret:**
```bash
# Delete the old secret
kubectl delete secret atoz-chatbot-secrets

# Recreate it from your updated .env file
kubectl create secret generic atoz-chatbot-secrets --from-env-file=.env

# Rolling restart — replaces pods one at a time (zero downtime if ≥2 replicas)
kubectl rollout restart deployment/atoz-chatbot

# Watch the new pods come up
kubectl rollout status deployment/atoz-chatbot
```

**Additional debug commands:**
```bash
# List all env vars visible inside the running pod
kubectl exec -it <pod-name> -- env | sort

# Open a shell inside the pod for interactive investigation
kubectl exec -it <pod-name> -- /bin/sh

# Inspect what keys are stored in the secret (values are base64-encoded)
kubectl get secret atoz-chatbot-secrets -o jsonpath='{.data}' | python3 -m json.tool
```

---

### Error 5 — `CrashLoopBackOff` — `LOG_LEVEL=INFO` rejected by uvicorn

**When it happened:** After the ARM64 → AMD64 fix, new pods started but crashed immediately.

**The error (from `kubectl logs <pod-name>`):**
```
Error: Invalid value for '--log-level': 'INFO' is not one of
'critical', 'error', 'warning', 'info', 'debug', 'trace'.
```

**Why this happens:**
The `.env` file sets `LOG_LEVEL=INFO` (uppercase). The `docker-entrypoint.sh`
passed this value directly to uvicorn's `--log-level` flag. Uvicorn only accepts
lowercase values and treats uppercase as invalid — so the process exited immediately
on every start.

**Fix:** Convert the value to lowercase inside `scripts/docker-entrypoint.sh`
before passing it to uvicorn:
```bash
LOG_LEVEL_LOWER=$(echo "${LOG_LEVEL:-info}" | tr '[:upper:]' '[:lower:]')
exec uvicorn chatbot.api:app \
    --host 0.0.0.0 \
    --port "${APP_PORT:-8000}" \
    --log-level "$LOG_LEVEL_LOWER"
```
`tr '[:upper:]' '[:lower:]'` works in all POSIX shells (not just bash), so it
is safe in a `#!/bin/sh` entrypoint.

---

### Error 6 — Fix didn't take effect — AKS node had the old image cached

**When it happened:** Immediately after the `LOG_LEVEL` fix was applied and
the image was re-pushed with the same `:v1` tag and `kubectl rollout restart` was run.

**The symptom:**
New pods were still showing the same `LOG_LEVEL` crash even after the entrypoint fix.

**Why this happens:**
When an image tag (`:v1`) already exists on a node, Kubernetes uses
`imagePullPolicy: IfNotPresent` by default for non-`latest` tags. This means
it skips pulling from ACR and runs the cached copy — so your fix never reached
the node even though ACR had the updated image.

**Fix:** Push the fixed image under a new tag (`:v2`) and update the deployment
to point at it. Kubernetes sees a new image reference, pulls fresh, and rolls out:
```bash
docker buildx build \
  --platform linux/amd64 \
  -t <YOUR-REGISTRY>.azurecr.io/atoz-chatbot:v2 \
  --push \
  .

kubectl set image deployment/atoz-chatbot \
  chatbot=<YOUR-REGISTRY>.azurecr.io/atoz-chatbot:v2

kubectl get pods -w
```

**Rule going forward:** Always increment the version tag (`:v2`, `:v3`, ...) when
pushing a code change. Never re-push a fix to an existing tag and expect AKS to
pick it up automatically.

---

## Deployment Status

| Item | Value |
|---|---|
| External IP | `<YOUR-EXTERNAL-IP>` |
| Health endpoint | `http://<YOUR-EXTERNAL-IP>/health` |
| Current image | `<YOUR-REGISTRY>.azurecr.io/atoz-chatbot:v2` |
| Running pods | 2 / 2 |
| Status | Live |

---

## Platform Architecture Quick Reference

| Where you run | CPU arch | Docker image must be |
|---|---|---|
| Mac Apple Silicon (M1/M2/M3/M4) | ARM64 | `linux/arm64` — works locally only |
| Mac Intel | AMD64 | `linux/amd64` — works everywhere |
| AKS default node pools | AMD64 | `linux/amd64` — always use this for cloud |
| Azure Container Instances | AMD64 | `linux/amd64` |
| AWS EC2 Graviton nodes | ARM64 | `linux/arm64` |

**Rule of thumb:** Always use `--platform linux/amd64` when the target is any
standard cloud VM. Only skip this if you have explicitly verified that your
cloud instances are ARM-based.
