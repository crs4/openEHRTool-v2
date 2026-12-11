# openEHRTool

A tool meant to make it easier to interact with an **openEHR** server API. This is the version 2 of openEHRTool. The old one can be found at https://github.com/crs4/openEHR-tool

| Version | Sync/Async | Frontend | Backend | Redis use | Authorization |
| ------  | ---- | -------- | ------- | ----- | --------- |
|   1     | Synchronous | HTML,JS,Bootstrap | Flask | Activity log | configuration file | 
|   2     | Asynchronous | Vue3 | FastAPI | Activity log, Caching of artefacts id, login sessions | login |

## Supported platforms

openEHRTool works against two openEHR data platforms, chosen with the
**Platform** dropdown on the login page:

- **EHRbase** (the default): the server URL is the usual `http://<host>/ehrbase/`.
- **FerroEHR** (https://ferroehr.eu): type the server root, e.g. `http://<host>/ferroehr/`;
  the backend talks to its `rest/openehr/v1` API and to the `rest/extensions/v1`
  admin extensions.

Both platforms share the same login convention (username, password and server
root URL). A few operations that FerroEHR does not expose — contribution
update, bulk template delete, admin directory delete, XML contributions —
return a clear error message instead of being silently skipped.

The backend publishes the whole route surface the page uses as OpenAPI:
**http://backend.localhost/docs** in the docker setups (ReDoc on `/redoc`, the
schema itself on `/openapi.json`), **http://localhost:5000/docs** in the local
install. Every route is listed there, grouped by tag — `auth`, `dashboard`,
`rsidebar`, `ehr`, `template`, `composition`, `contribution`, `query`,
`demographic`, `archetype`, `form`, `terminology`, `message`, `admin`,
`admin-extensions`, `log` — including the ones only one of the two platforms
answers; [The API surface](#the-api-surface) at the end of this file repeats
the whole list. The schema declares no security scheme, so Swagger UI cannot
attach the session token: it is a reference for routes, parameters and models,
and `/auth/login` is the only call that can actually be tried from it.

# Table of contents

- [How to install and run](#how-to-install-and-run)
  - [Which URL to open](#which-url-to-open)
  - [If the browser shows *404 page not found*](#if-the-browser-shows-404-page-not-found)
  - [Docker "All in One" with EHRbase](#-docker-all-in-one-with-ehrbase-)
  - [Docker "Separated" with EHRbase](#-docker-separated-with-ehrbase-)
  - [Docker "All in One" with FerroEHR](#-docker-all-in-one-with-ferroehr-)
  - [Docker "Separated" with FerroEHR](#-docker-separated-with-ferroehr-)
  - [Installing and running locally](#-installing-and-running-locally)
- [Configuration](#configuration)
  - [Required: SECRET_KEY](#required-secret_key)
  - [Optional environment variables](#optional-environment-variables)
  - [Settings file](#settings-file)
- [Logging in and sessions](#logging-in-and-sessions)
- [Using the tool](#using-the-tool)
- [Running the tests](#running-the-tests)
- [Project structure](#project-structure)
- [Features](#features)
  - [ADL generations (FerroEHR)](#adl-generations-ferroehr)
  - [ADL generations (EHRbase)](#adl-generations-ehrbase)
  - [Server version and route choice (EHRbase)](#server-version-and-route-choice-ehrbase)
  - [Demographic domain (FerroEHR)](#demographic-domain-ferroehr)
  - [Composition item tags (both platforms)](#composition-item-tags-both-platforms)
  - [Composition item tags (EHRbase)](#composition-item-tags-ehrbase)
  - [EHR and ehr_status tags (FerroEHR)](#ehr-and-ehr_status-tags-ferroehr)
  - [EHR and ehr_status tags (EHRbase)](#ehr-and-ehr_status-tags-ehrbase)
  - [Loading the payload from a file](#loading-the-payload-from-a-file)
  - [EHR subject namespaces (FerroEHR)](#ehr-subject-namespaces-ferroehr)
  - [EHR subject namespaces (EHRbase)](#ehr-subject-namespaces-ehrbase)
  - [Contribution listing (FerroEHR)](#contribution-listing-ferroehr)
  - [Stored queries (FerroEHR)](#stored-queries-ferroehr)
  - [Stored queries (EHRbase)](#stored-queries-ehrbase)
  - [Archetype domain (FerroEHR)](#archetype-domain-ferroehr)
  - [Stored definitions on the right sidebar (FerroEHR)](#stored-definitions-on-the-right-sidebar-ferroehr)
  - [Stored definitions on the right sidebar (EHRbase)](#stored-definitions-on-the-right-sidebar-ehrbase)
  - [Forms built from the template (both platforms)](#forms-built-from-the-template-both-platforms)
  - [Terminology domain (FerroEHR)](#terminology-domain-ferroehr)
  - [Messaging and cohort queries (FerroEHR)](#messaging-and-cohort-queries-ferroehr)
  - [Admin methods (both platforms)](#admin-methods-both-platforms)
  - [Admin extensions (FerroEHR)](#admin-extensions-ferroehr)
- [Screenshots](#screenshots)
  - [EHRbase](#ehrbase)
  - [FerroEHR](#ferroehr)
- [The API surface](#the-api-surface)
- [Acknowledgments](#acknowledgments)

# How to install and run

## Which URL to open

The app is a single page served by the frontend, so you always open the **frontend** address in the browser; the backend is called by the page in the background and is never typed in. The address depends on how you deployed it:

| Setup | Open in the browser | Backend used by the page | EHRBase URL to type at login |
| ----- | ------------------- | ------------------------ | ---------------------------- |
| Docker All in One with EHRbase (`ehrbase-compose-total.yml`) | `http://frontend.localhost` | `http://backend.localhost` (Traefik) | `http://ehrbase:8080/ehrbase/` |
| Docker All in One with EHRbase, port 80 busy (`ehrbase-compose-total-port8088.yml`) | `http://frontend.localhost:8088` | `http://backend.localhost:8088` (Traefik) | `http://ehrbase:8080/ehrbase/` |
| Docker Separated with EHRbase (`openehrtool-compose.yml`) | `http://frontend.localhost` | `http://backend.localhost` (Traefik) | `http://<bridge-ip>:8080/ehrbase/`, e.g. `http://172.17.0.1:8080/ehrbase/` |
| Docker Separated with EHRbase, port 80 busy (`openehrtool-compose-port8088.yml`) | `http://frontend.localhost:8088` | `http://backend.localhost:8088` (Traefik) | `http://<bridge-ip>:8080/ehrbase/` |
| Docker All in One with FerroEHR (`ferroehr-compose-total.yml`) | `http://frontend.localhost` | `http://backend.localhost` (Traefik) | `http://ferroehr:8080/ferroehr/` |
| Docker Separated with FerroEHR (`ferroehr-compose.yml` + `openehrtool-compose.yml`) | `http://frontend.localhost` | `http://backend.localhost` (Traefik) | `http://<bridge-ip>:8080/ferroehr/`, e.g. `http://172.17.0.1:8080/ferroehr/` |
| Local install (`npm run dev` + `python -m app`) | `http://frontend.localhost:5173` (or `http://localhost:5173`) | `http://localhost:5000` | the address of your EHRBase, e.g. `http://localhost:8080/ehrbase/`, or of your FerroEHR, e.g. `http://localhost:8080/ferroehr/` |

A few notes:

- The two docker setups route both services through **Traefik on port 80** (or 8088) by hostname, which is why `/etc/hosts` needs `frontend.localhost` and `backend.localhost`: the browser resolves them to Traefik, and Traefik sends the request to the frontend or backend container according to the `Host` header. The backend port 5000 is not published on the host in these setups.
- In the local install there is no Traefik: Vite serves the page on port 5173 and the backend listens directly on 5000. The frontend picks the backend from `frontend-vue/src/config.js` (`localhost:5000`), overridable with `VITE_BACKEND_HOSTNAME`. Prefer `http://frontend.localhost:5173` over `http://localhost:5173`: it resolves to `127.0.0.1` through the `/etc/hosts` entry above, so it is the same page, but the origin then matches the default `CORS_ORIGINS` and is consistent with the docker setups.
- The **EHRBase URL** in the last column is not a deployment address: it is typed into the login form and tells openEHRTool which EHRBase to talk to (with the platform dropdown set to **FerroEHR** the same field takes the FerroEHR url instead). In the All in One compose the CDR container lives in the same docker network, so the backend reaches it by service name (`http://ehrbase:8080/ehrbase/`, `http://ferroehr:8080/ferroehr/`); in the Separated setup it is on another network, so the backend must reach it through the docker bridge IP.
- If the page loads but the login reports *"Cannot reach the openEHRTool server"*, you are probably on an origin missing from `CORS_ORIGINS` (see [Optional environment variables](#optional-environment-variables)): the origin includes the port, so `http://frontend.localhost:8088` and `http://frontend.localhost` are different entries.
- If the login instead reports *"Cannot reach the EHR server at '…'"*, the backend could not open a connection to the address you typed: the host is misspelled (a common one is `locahost`), or the EHR server is not running / not on the network the backend container can see. The message names the host it tried to resolve.
- The Traefik dashboard, if useful for debugging the routing, is at `http://localhost:9090`.
- **Retrieve Composition** on FerroEHR needs a template when the output format is
  *FLAT* or *STRUCTURED*: those answers are web-template renderings, and FerroEHR
  takes the template in the `openehr-template-id` header, so the method shows a
  *Template Name* dropdown next to the ids. Without it the request is refused
  with `templateid is required for flat compositions on FerroEHR`; *JSON* and
  *XML* need no template. EHRbase names the generation in `?format=` and ignores
  the template.
- **Update Template** on FerroEHR replaces the template, it does not edit it in
  place: the server serves no update route (a `PUT` on the template answers 405
  and re-uploading the same id answers 409 *already exists*), so the tool reads
  the OPT it holds, removes it with
  `DELETE /rest/extensions/v1/admin/template/{id}` and uploads the new source.
  A file the server rejects puts the previous version back, so a bad upload
  cannot lose the template. The replace is refused with 409 while committed
  compositions still reference it (`template 'x' is still referenced by N
  committed version(s)`): delete those compositions first. It also needs the
  FerroEHR admin API switched on (`FERROEHR__API__ADMIN=true`), otherwise the
  delete answers 405.
- The sidebar lists come from a Redis cache (`key_ehrs`, `key_templates`,
  `key_compositions`, `key_queries`, `key_parties`, and on FerroEHR
  `key_templates_adl2`, `key_archetypes_adl14`, `key_archetypes_adl2`) that the
  tool keeps in step as it inserts and deletes. Artefacts removed **outside**
  the tool (or by resetting the EHR
  server) leave stale entries: retrieving one now answers `404: COMPOSITION
  <id>` and drops that entry, and `docker exec <redis> redis-cli del
  key_compositions` clears a whole list so the next page load re-reads the
  server.

### If the browser shows *404 page not found*

That plain text answer comes from **Traefik**, not from the frontend: it means Traefik received the request but knows no router for `frontend.localhost`, i.e. it never read the `traefik.http.*` labels from the containers. Check it in this order:

1. `http://localhost:9090/api/http/routers` — if only `api@internal` and `dashboard@internal` appear, the docker provider is not working.
2. `docker logs openehrtool-v2-traefik-1` — the usual cause is a version mismatch between the Traefik image and a recent Docker Engine:

   ```
   Failed to retrieve information of the docker client and server host
   error="Error response from daemon: client version 1.24 is too old. Minimum supported API version is 1.40"
   ```

   Docker Engine 28 and newer dropped the old API versions, and `traefik:v3.0` still talks API 1.24, so its docker provider never starts (setting `DOCKER_API_VERSION` does not help: the version is hardcoded in that release). The compose files therefore use **`traefik:v3.7`**; if you pinned an older image, use v3.5 or newer.
3. Otherwise check the two usual mistakes: the `/etc/hosts` entries are missing (the browser then talks to something else), or the stack was started from a compose file whose services are not on the `traefik-net` network that Traefik watches.

### &#x1F335; Docker "All in One" with EHRbase &#x1F335;
If you don't already have a working ehrbase server you can opt for the docker compose script that runs all the applications(EHRBase, openEHRTool and Redis) in the same docker subnet.

#### Steps

Add to /etc/hosts the following lines:
```
127.0.0.1	frontend.localhost
127.0.0.1	backend.localhost
```
Build the images. From the root directory of the project run:
```
docker compose -f ehrbase-compose-total.yml build
```
then start the services:
```
docker compose -f ehrbase-compose-total.yml up -d
```
`docker compose ... build` is what tags the images the `up` command starts.
`docker buildx bake -f <file>` compiles the same targets but leaves them in
the build cache **untagged**, so `up -d` silently starts whatever image of
that name was built last time - an old one, with old pages in it. The same
applies to every setup below.
Now open the browser and type the address:
```
http://frontend.localhost
```
In the login mask type a username and password for a user already registered in EHRBase. The server address will be http://ehrbase:8080/ehrbase/

For instance, recalling the default user in EHRBase:
```
username:  ehrbase-user
password:  SuperSecretPassword
server url: http://ehrbase:8080/ehrbase/
```

**Note**: The ehrbase-compose-total file adopts EHRBase version 2.15.0 . That is the latest version of EHRBase tested with the tool. 

**Note**2: If you have port 80 already in use by another program, e.g., you want to run aqlbetter https://github.com/crs4/aqlbetter-dockerized, then use ehrbase-compose-total-port8088.yml instead of ehrbase-compose-total.yml and optionally replace 8088 with the port of your choice. Start by removing the old frontend image:
```
docker image rm openehrtool-v2-frontend:latest
```
and then rebuild it:
```
docker compose -f ehrbase-compose-total-port8088.yml up -d
```
and then access the frontend at http://frontend.localhost:8088 (replace 8088 with your chosen port if different).

**Note**3: all compose files ship with a placeholder `SECRET_KEY=change-me-to-a-long-random-string` for the backend. **Change it before any non-local deployment** (see [Required: SECRET_KEY](#required-secret_key)).


### &#x1F335; Docker "Separated" with EHRbase &#x1F335;
EHRBase is run in a network/docker-compose separated from openEHRTool. openEHRTool itself is started with `openehrtool-compose.yml` (Traefik, frontend, backend, Redis: no CDR inside, the platform is chosen at login).

#### Steps
Copy the .env.ehrbase file to the directory where the EHRBase compose file is located.
Start EHRBase.
```
docker compose up -d
```
 Let's suppose it is running at host localhost:8080
 
Add to /etc/hosts the following lines:
```
127.0.0.1	frontend.localhost
127.0.0.1	backend.localhost
```
Build the images. From the root directory of the project run:
```
docker compose -f openehrtool-compose.yml build
```
then start the services:
```
docker compose -f openehrtool-compose.yml up -d
```
Now open the browser and type the address:
```
http://frontend.localhost
```
In the login mask choose a username and password for a user already registered in EHRBase. 
To get the server address find the bridge ip
```
docker network inspect bridge --format='{{(index .IPAM.Config 0).Gateway}}'
```
output will be something like 172.17.0.1 . The server url will be then:
```
http://172.17.0.1:8080/ehrbase/
```
For instance, recalling the default user in EHRBase:
```
username:  ehrbase-user
password:  SuperSecretPassword
server url: http://172.17.0.1:8080/ehrbase/
```

**Note**: If you have port 80 already in use by another program, e.g., you want to run aqlbetter https://github.com/crs4/aqlbetter-dockerized, then use openehrtool-compose-port8088.yml instead of openehrtool-compose.yml and optionally replace 8088 with the port of your choice. Start by removing the old frontend image:
```
docker image rm openehrtool-v2-frontend:latest
```
and then rebuild it:
```
docker compose -f openehrtool-compose-port8088.yml up -d
```
and then access the frontend at http://frontend.localhost:8088 (replace 8088 with your chosen port if different).


### &#x1F335; Docker "All in One" with FerroEHR &#x1F335;
The FerroEHR counterpart of the All in One setup: `ferroehr-compose-total.yml` runs openEHRTool (Traefik, frontend, backend, Redis) **and** the [FerroEHR](https://ferroehr.eu) Clinical Data Repository with its identity source FerroPIX and its terminology server FerroTERM, all in the same docker subnet (`traefik-net`). The Terminology page works out of the box: see [Terminology domain (FerroEHR)](#terminology-domain-ferroehr).

#### Steps

Add to /etc/hosts the following lines:
```
127.0.0.1	frontend.localhost
127.0.0.1	backend.localhost
```
Build the images. From the root directory of the project run:
```
docker compose -f ferroehr-compose-total.yml build
```
then start the services:
```
docker compose -f ferroehr-compose-total.yml up -d --wait
```
Now open the browser and type the address:
```
http://frontend.localhost
```
In the login mask choose the platform **FerroEHR** (the dropdown under the server url field, EHRbase is the default). The compose file provisions the quickstart user described in the FerroEHR documentation, so type:
```
username:  ferroehr
password:  ferroehr
server url: http://ferroehr:8080/ferroehr/
```
The backend reaches the CDR by service name on the shared network.

**Note**: `ferroehr-compose-total.yml` adopts FerroEHR 5.7.0 with FerroPIX 0.0.26 and FerroTERM 0.4.5. That is the latest version tested with the tool.

**Note**2: the file needs **Docker Compose 2.35.0 or newer**: the FerroEHR server configuration travels as an inline compose `configs:` entry, so no other checkout is required, and FerroTERM reads the bundled terminology through a compose `type: image` volume mount.

**Note**3: do not run it together with `ehrbase-compose-total.yml` (the EHRbase one): both want port 80 (Traefik) and port 8080 (the CDR).

**Note**4: the stack follows the official FerroEHR quickstart posture — a mock identity issuer, the `sandbox` deployment profile, open CORS and the RBAC gate off, the Basic user `ferroehr` with every SMART scope. It is meant for local evaluation, not for real data: see the installation chapter of the FerroEHR documentation (https://ferroehr.eu/docs/latest/installation/compose.html) before deploying anything real. The file also keeps commented-out blocks for the FerroEHR Viewer and for multimedia externalization to an S3 gateway (SeaweedFS): uncomment them to get them back.


### &#x1F335; Docker "Separated" with FerroEHR &#x1F335;
FerroEHR is run in a network/docker-compose separated from openEHRTool: `ferroehr-compose.yml` starts only the FerroEHR stack (the CDR, its PostgreSQL, FerroPIX with its store and sealing key, FerroTERM, the development identity issuer, and two one-shot jobs that load the professional templates and provision the quickstart user). openEHRTool itself is started with `openehrtool-compose.yml` (Traefik, frontend, backend, Redis: no CDR inside, the same file the EHRbase Separated setup uses). The Terminology page works out of the box: the tool only talks to the CDR, which reaches FerroTERM on the compose network; see [Terminology domain (FerroEHR)](#terminology-domain-ferroehr).

#### Steps
Start the FerroEHR stack. Because the openEHRTool backend runs in another compose project, it must reach the CDR through the docker bridge, so publish the ports on all interfaces with `FERROEHR_BIND_HOST`:
```
FERROEHR_BIND_HOST=0.0.0.0 docker compose -f ferroehr-compose.yml up -d --wait
```
Let's suppose it is running at host localhost:8080.

Add to /etc/hosts the following lines:
```
127.0.0.1	frontend.localhost
127.0.0.1	backend.localhost
```
Build the images. From the root directory of the project run:
```
docker compose -f openehrtool-compose.yml build
```
then start the services:
```
docker compose -f openehrtool-compose.yml up -d
```
Now open the browser and type the address:
```
http://frontend.localhost
```
In the login mask choose the platform **FerroEHR**. To get the server address find the bridge ip
```
docker network inspect bridge --format='{{(index .IPAM.Config 0).Gateway}}'
```
output will be something like 172.17.0.1 . The server url will be then:
```
http://172.17.0.1:8080/ferroehr/
```
For the quickstart user provisioned by the stack:
```
username:  ferroehr
password:  ferroehr
server url: http://172.17.0.1:8080/ferroehr/
```

**Note**: without `FERROEHR_BIND_HOST` the stack publishes 8080 on `127.0.0.1` only, which a container cannot reach. That default is fine when openEHRTool itself does not run in docker (see [Installing and running locally](#-installing-and-running-locally)): log in then with the server url `http://localhost:8080/ferroehr/`.

**Note**2: like the All in One variant, this file follows the FerroEHR quickstart posture (mock issuer, sandbox profile) and needs Docker Compose 2.35.0 or newer; see the notes in the previous section.

## &#x1F335; Installing and running locally&#x1F335;

Add the same two `/etc/hosts` lines used by the docker setups (see above): they are what makes `http://frontend.localhost:5173` resolve.

### Frontend

Install node js for your OS. For instance, for linux:
```
curl -o- https://raw.githubusercontent.com/nvm-sh/nvm/v0.40.3/install.sh | bash
\. "$HOME/.nvm/nvm.sh"
nvm install 22
```
clone the project:
```
https://github.com/sasurfer/openEHRTool-v2.git
```
Go to to the frontend directory:
```
cd openEHRTool-v2/frontend-vue
```
install the required packages:
```
npm install
```
run the server with:
```
npm run dev
```
The frontend is then served by Vite on port **5173** (the port is set in `frontend-vue/vite.config.js`). Open it as **http://frontend.localhost:5173** — this needs the `127.0.0.1 frontend.localhost` line in `/etc/hosts` shown above; http://localhost:5173 works too and is the same page, but `frontend.localhost:5173` keeps the origin identical to the docker setups and in the default `CORS_ORIGINS` list. It talks to the backend at `localhost:5000`; to point it somewhere else set the environment variable `VITE_BACKEND_HOSTNAME` (e.g. `VITE_BACKEND_HOSTNAME=myhost:5000 npm run dev`) or edit `frontend-vue/src/config.js`. See [Which URL to open](#which-url-to-open) for the address to type in the browser in each setup.

**Why 5173 and not 8180**: 5173 is Vite's own default, and the port the tool used before is taken by the FerroEHR stacks — `ferroehr-compose.yml` and `ferroehr-compose-total.yml` publish the development identity issuer on `127.0.0.1:8180`. With those stacks up, a dev server on 8180 loses the IPv4 loopback to docker and the browser reaches the issuer instead of the page, which answers `no routes found`. If you move the dev server to another port anyway, add that origin to `CORS_ORIGINS` (next note).

**Why the dev server binds `127.0.0.1`**: `vite.config.js` sets `server.host` explicitly. Vite's default `localhost` can bind the IPv6 loopback alone, and then the page answers `http://[::1]:5173` but not `http://frontend.localhost:5173`, because the `/etc/hosts` entry this setup documents names `127.0.0.1`. If you would rather listen on every interface, set `host: true` and add that origin to `CORS_ORIGINS`.

**Note**: the browser identifies a page by its *origin*, port included, so `http://frontend.localhost:5173` is a different origin than `http://frontend.localhost`. The default `CORS_ORIGINS` of the backend already allows the Vite dev origins (see [Optional environment variables](#optional-environment-variables)); if you serve the frontend on another port, add that origin, otherwise every call is blocked by the browser and the login page reports the backend as unreachable.

### Backend

#### Redis
Go to the redis directory. From the root directory of the project run:
```
cd redis
```
start the redis server:
```
redis-server ./redis.conf

```
#### FastAPI


Install python 3.11 or greater and pip. Then go to the backend directory. From the root directory of the project run:
```
cd backend-fastapi
```
create a virtual environment:
```
python3 -m venv venv
source venv/bin/activate

```
install the required packages:
```
pip install -r requirements.txt
```
Set the secret key (mandatory, see [Required: SECRET_KEY](#required-secret_key)):
```
export SECRET_KEY="$(python3 -c 'import secrets; print(secrets.token_hex(32))')"
```
Now you can start the backend:
```
python -m app
```
The API listens on port 5000. If `SECRET_KEY` is not set the server refuses to start and prints an explanatory error.

# Configuration

## Required: SECRET_KEY

The backend signs the login JWT tokens with the secret key taken from the **`SECRET_KEY` environment variable**. The server **refuses to start** if it is not set, because a hardcoded or predictable key would let anyone forge valid tokens.

Generate a long random value and keep it private, for example:
```
python3 -c 'import secrets; print(secrets.token_hex(32))'
```
- In the docker compose files it is set in the `backend` service `environment:` section (`SECRET_KEY=change-me-to-a-long-random-string`): change it for anything other than local experimentation.
- When running locally, export it in the shell before starting the backend (`export SECRET_KEY=...`).

Note: changing the key invalidates all previously issued tokens (users must log in again).

## Optional environment variables

| Variable | Meaning | Default |
| -------- | ------- | ------- |
| `SECRET_KEY` | Key used to sign JWT auth tokens (**required**) | none (startup fails) |
| `HTTP_TIMEOUT_SECONDS` | Timeout in seconds for the requests the backend sends to EHRBase | `20` |
| `CORS_ORIGINS` | Comma-separated list of origins allowed by CORS | `http://frontend.localhost`, `http://frontend.localhost:5173`, `http://localhost:5173`, `http://127.0.0.1:5173` |
| `EHRBASESERVER_nodename` | EHRBase node name (overrides the settings file) | from settings file |
| `REDISSERVER_hostname` | Redis host (overrides the settings file) | `localhost` |
| `REDISSERVER_port` | Redis port (overrides the settings file) | `6379` |
| `OPENEHRTOOL_FORMS_DIR` | Folder holding one JSON file per saved form | `backend-fastapi/forms` |

An origin includes its port: `http://frontend.localhost` (nginx behind Traefik, port 80) and `http://frontend.localhost:5173` (Vite dev server) are **two different origins**, and both are in the default list. If you serve the frontend somewhere else, list that exact origin, for example:

```
CORS_ORIGINS=http://frontend.localhost,http://myhost:3000
```

A missing origin is not reported as an HTTP error: the browser silently blocks the response and the login page shows *"Cannot reach the openEHRTool server"*. The backend logs the effective list at startup (`CORS allowed origins: ...`), and the browser console shows a CORS message.

## Settings file

`backend-fastapi/app/configuration/openehrtool.cfg` holds the static settings:

```ini
[EHRBASESERVER]
nodename = local.ehrbase.org

[REDISSERVER]
hostname = localhost
port = 6379
```

An optional `[SERVER]` section can also carry `http_timeout_seconds` and `cors_origins` (the environment variables above take precedence). Usually you don't have to change any of this.

## Frontend

In `frontend-vue/src/config.js` the default for the backend is set (`localhost:5000`). It can also be overridden at build/serve time with the `VITE_BACKEND_HOSTNAME` environment variable. Usually you don't have to change it.

# Logging in and sessions

- openEHRTool does not have its own user database: you log in with the **credentials of a user registered in EHRBase**, plus the **EHRBase server URL** you want to work against. The backend validates them by calling EHRBase.
- On success the backend:
  - creates a **server-side session in Redis** (it stores the EHRBase credentials and URL, so they never stay in the browser);
  - returns a **JWT token** that references that session.
- Sessions and tokens **expire after 8 hours**; an expired session makes every request fail with `401` and the frontend redirects to the login page.
- **Logout** both clears the browser storage and deletes the session from Redis, so the token is invalidated server-side.
- The frontend router is guarded, but the guard does **not** trust the token stored in the browser: the first protected page of a page load is opened only after `GET /auth/session` accepts the token. A leftover, expired or hand-made token is rejected (`401`), removed from `localStorage` and the user is sent back to `/login`.

# Using the tool

After logging in, the left sidebar gives access to the sections, each organized by *method* (the operation) and its parameters:

- **Home / Dashboard** – counts of EHRs, templates, compositions and queries, with charts of operations by method type and outcome.
- **EHR** – create/get/update/delete EHRs, EHR status, directories and folder items, timeline queries.
- **Template** – list templates, get a template (OPT/ADL1.4/JSON), upload (or update/delete) templates.
- **Composition** – post/get/update/delete compositions (FLAT, RAW JSON, STRUCTURED or XML formats), versioned-composition queries, batch inserts, example composition generation.
- **Query (AQL)** – run ad-hoc AQL queries, store/list/get/delete stored queries, run stored queries (GET or POST), query parameters, fetch/offset paging.
- **Contribution** – post/get contributions (JSON or XML), audit metadata.
- **Admin** – administrative operations: update/delete templates, update/delete EHRs, delete stored queries and directories, delete contributions.
- **Log** – browse the activity log recorded in Redis, filterable by user/outcome/order.
- **Form** – generates a data-entry form from a template's WebTemplate, saves it under `forms/` and posts the flat composition it describes (both platforms, see [Forms built from the template](#forms-built-from-the-template-both-platforms)).

The right sidebar caches the ids of the artefacts (EHRs, templates, compositions, queries, and on a FerroEHR session the demographic parties, each shown with its kind, plus the definitions the server stores: ADL 2 templates and ADL 1.4 / ADL 2 archetypes) seen in the current session, and the info modals (the "i" buttons) list them. Results are shown in a window where you can copy or download them as a file.

# Running the tests

Both suites are self-contained: **no EHRBase server, Redis instance or network access is needed** (the backend tests use in-memory fakes for Redis and EHRBase).

## Backend tests

From `backend-fastapi`:

```
python3 -m venv venv
source venv/bin/activate
pip install -r requirements.txt -r requirements-test.txt
python -m pytest tests
```

or with Docker, from `backend-fastapi`:

```
docker build -t openehrtool-backend-test -f Dockerfile.test .
docker run --rm openehrtool-backend-test
```

The suite covers:

- `tests/unit/` – configuration and Redis client, security/JWT, the session layer, request/response helpers, the EHRBase client modules (composition in all four formats plus the batch insert, EHR status/versions, AQL queries, templates), the sidebar/dashboard backends, utilities (including the search-expression parser and log filters), models, xdiff.
- `tests/integration/` – the full FastAPI app exercised through its HTTP routes (auth login/logout and session lifecycle, EHR, template, composition/contribution, query, sidebar, admin, dashboard/log routes) against fake Redis/EHRBase.

### Coverage

`pytest-cov` is part of `requirements-test.txt` (and of the test image), so add the coverage flags to the same command:

```
python -m pytest tests --cov=app --cov-report=term
docker run --rm openehrtool-backend-test python -m pytest tests --cov=app --cov-report=term
```

Use `--cov-report=html` to get a browsable report in `htmlcov/`, and `--cov=app/routes/query` to measure a single module. Current overall coverage of `app/` is about 72%: the EHRBase layer modules (`composition.py` 98%, `rsidebar.py` 96%, `dashboard.py` 96%, `query/query.py` 83%) and the auth routes (100%) are well covered, while the older route handlers (`routes/ehr` 52%, `routes/admin` 42%, `routes/composition` 62%) and the admin/EHR client modules are the lowest.

## Frontend tests

From `frontend-vue`:

```
npm install
npm test          # single run (vitest)
npm run test:watch  # watch mode
npm run test:coverage  # vitest + V8 coverage report
```

Coverage uses `@vitest/coverage-v8` (dev dependency) and is configured in `vitest.config.js` (`coverage.reporter: ['text', 'html']`, sources limited to `src/**`), so `npm run test:coverage` prints a per-file table and writes a browsable report to `coverage/`. Overall statement coverage of `src/` is about 32%: the shared helpers, router, sidebar and UI components are near 100%, while the big page views (`ADMINPage`, `EHRPage`, `FORMPage`, …) are only partially covered.

The suite covers:

- `tests/unit/` – configuration, the session helpers (`src/auth.js`), UI components (spinners, modals, sidebar), the router route table, the Login view logic.
- `tests/integration/` – views mounted with a real router and a mocked axios (jsdom): login flow, dashboard loading and logout, sidebar data loading, 401 handling, and the router guard (a stale token must not open a protected page).

A linter is also available:

```
npm run lint
```

# Project structure

```
openEHRTool-v2/
├── backend-fastapi/        FastAPI backend
│   ├── app/
│   │   ├── configuration/openehrtool.cfg   redis/nodename settings
│   │   ├── dependencies/                   auth + session dependencies
│   │   ├── routes/                         REST endpoints (auth, ehr, template,
│   │   │                                   composition, contribution, query,
│   │   │                                   form, rsidebar, dashboard, log, admin)
│   │   ├── backend_ehrbase/                EHRBase HTTP client
│   │   ├── backend_redis/                  Redis client
│   │   ├── config.py                       env/cfg configuration (SECRET_KEY, ...)
│   │   ├── formdoc.py                      the form document: shared by both platforms
│   │   ├── security.py                     JWT creation/validation
│   │   └── utils.py                        log filters, search parser, helpers
│   └── tests/                              unit + integration tests (pytest)
├── forms/                                  one JSON file per saved form (runtime)
├── frontend-vue/           Vue 3 frontend (Vite)
│   ├── src/views/                          one view per sidebar section
│   ├── src/components/                     modals, sidebar, charts, form node
│   ├── src/auth.js                         session helpers (token, /auth/session)
│   ├── src/router/                         routes + auth guard
│   └── tests/                              unit + integration tests (vitest)
├── redis/redis.conf        Redis configuration
├── screenshots/ehrbase/    the screenshots of the tool on an EHRbase server
├── screenshots/ferroehr/   the screenshots of the tool on a FerroEHR server
├── traefik/traefik.yml     reverse proxy used by the compose files
├── openehrtool-compose.yml         openEHRTool only (Traefik, frontend, backend,
│                                   Redis; the CDR is external: EHRbase or FerroEHR)
├── openehrtool-compose-port8088.yml  same as openehrtool-compose.yml on port 8088
├── ehrbase-compose-total.yml       everything (EHRBase + openEHRTool + Redis)
├── ehrbase-compose-total-port8088.yml  same as ehrbase-compose-total.yml on port 8088
├── ferroehr-compose.yml    FerroEHR + FerroPIX + FerroTERM only (external openEHRTool)
└── ferroehr-compose-total.yml  everything (FerroEHR + FerroTERM + openEHRTool + Redis)
```

# Features

What the tool offers, one section per capability. A section titled
*(FerroEHR)* or *(EHRbase)* describes what that platform does; one titled
*(both platforms)* describes the shared surface and how each server answers it.
Where a capability exists on both, the two sections sit side by side.

## ADL generations (FerroEHR)

FerroEHR serves the **ADL 1.4** and **ADL 2** template generations side by
side. The tool never guesses the generation from the artefact: the Template
page offers *List Templates (ADL2)*, *Retrieve Template by Name (ADL2)*
(source or compiled OPT JSON) and *Insert Template (ADL2)* (plain ADL 2
source) next to the ADL 1.4 three, and you pick which one to run. The
*Retrieve Example Composition* method on the Composition page gets the same
ADL choice when the session is FerroEHR.

## ADL generations (EHRbase)

EHRbase stores **ADL 1.4** templates as compiled OPT XML and has no ADL 2
template store: it declares `definition/template/adl2` in its own OpenAPI,
but the controller answers `501 Not Implemented`. The ADL 2 methods are not
hidden on an EHRbase session — the tool asks, and the server's answer is what
appears in the results panel:

```
EHRbase does not implement the ADL2.0 template API: the server answers 501 Not Implemented
```

*Convert Template to ADL2.0* is the one template method that is not offered
there, because the conversion route is FerroEHR's own extension. What EHRbase
keeps of a template is the OPT XML an upload carried, so the sidebar lists
only the ADL 1.4 ones (see *Stored definitions on the right sidebar
(EHRbase)* below).

## Server version and route choice (EHRbase)

An EHRbase login is validated by asking the server itself: `GET {root}/rest/status`,
and anything other than `200` is reported as `401 Invalid credentials`. The
version the server reports is kept in the session and shown in the dashboard's
server panel as *Server version*, and the backend uses it to decide which of
EHRbase's two generations of routes to call:

- **above 2.5.0** everything goes through the openEHR root: every composition
  flavour is posted to `ehr/{ehr_id}/composition` (the raw JSON one carrying
  `format=JSON`), example compositions come from
  `definition/template/adl1.4/{id}/example`, and the WebTemplate a form is
  built from is read with `Accept: application/openehr.wt+json`;
- **2.5.0 and older** predates part of that API, so the `flat` and `structured`
  composition posts and the example generation fall back to the ECIS root,
  `rest/ecis/v1/` (where the EHR id travels in an `ehrId` query parameter), the
  raw JSON post asks for `format=RAW`, and the WebTemplate is read from
  `rest/ecis/v1/template/{id}`.

Nothing on the page changes with the server version — the same method, the same
format radio, a different URL underneath. FerroEHR is not version-gated this
way: its login does an authenticated `OPTIONS` against the capability manifest,
and the server and specification versions it declares there are only recorded
for the dashboard's server panel.

## Demographic domain (FerroEHR)

The **Demographic** page (sidebar icon, last entry) covers FerroEHR's
party endpoints: create, retrieve, update and delete parties of every kind
(*person*, *organisation*, *role*, *group*, *agent* — the kind is always
chosen explicitly, never inferred), retrieve/replace/delete party item
tags, and retrieve versioned parties (latest version, versioned info,
revision history, at a given time or by version uid). With an EHRbase
session the page explains that the domain is FerroEHR-only.

The same page also covers the rest of FerroEHR's demographic domain:
**demographic CONTRIBUTIONs** (create and retrieve under
`demographic/contribution`) and **party relationships** — create, retrieve,
update and delete `party_relationship` resources (updates and deletes carry
the current version id as `If-Match`, retrievals accept an optional
`version_at_time`), retrieve a party's **reverse relationships**, and
retrieve the **versioned party relationship** container (latest version,
versioned info, revision history, at a given time or by version uid).

A party is addressed by the id FerroEHR hands back, which is a *versioned*
id (`01a23798-f653-71f2-a368-83887e1630b3::ferroehr.local::1`), not a bare
UUID; a bare UUID is accepted too, since it addresses the same party. That
id arrives in the `ETag` of the create answer as a weak validator
(`W/"01a23798-…"`), so the `W/` and the quotes are stripped before the id is
reported back — keeping them would hand back an id the next request refuses.
Anything that is neither form is refused by the tool, naming the shape it
should have.

With a FerroEHR session the right sidebar also gains a **party** icon: the
popup lists the parties it knows about, each with its kind
(`01a23798-…::ferroehr.local::1 # person`). FerroEHR exposes no party
listing endpoint, so the list comes from demographic AQL
(`SELECT p/uid/value FROM PERSON p`, and the same for `ORGANISATION` and
`ROLE`), cached in Redis under `key_parties` and kept in step as the tool
creates and deletes parties. AQL accepts only those three demographic roots,
so an *agent* or *group* party cannot be listed — it is still reachable by
id, and one created through the tool appears in the list until the cache is
rebuilt.

## Composition item tags (both platforms)

Item tags on compositions are offered by both servers, and the Composition
page always shows *Retrieve Composition Tags*, *Replace Composition Tags* and
*Delete Composition Tag*. What differs is where the server keeps them and
what the payload looks like.

On **FerroEHR** they live under the openEHR tree,
`rest/openehr/v1/ehr/{ehr_id}/composition/{composition_id}/tags`, and the tag
set is a **map**: *Replace Composition Tags* takes
`{"project": "openEHRTool demo", "reviewed": "true"}` and *Delete Composition
Tag* names the key in the path.

## Composition item tags (EHRbase)

EHRbase has the same three operations under its **experimental Item Tag API**:
`rest/experimental/tags/ehr/{ehr_id}/composition/{versioned_object_uid}/item_tag`,
a root of its own next to the openEHR one, and **off by default**. Turn it on
in `.env.ehrbase`, which the EHRbase stacks here now do:

```
EHRBASE_REST_EXPERIMENTAL_TAGS_ENABLED=true
```

With the flag off there is no route to answer, and the results panel says so
instead of showing an empty list. The composition is addressed by the id the
tool already holds: a bare UUID is accepted, the full
`uuid::origin::checksum` too. The API is **bulk**, and the tool papers over
the difference from FerroEHR:

- *Retrieve Composition Tags* returns the whole list, every row carrying its
  own `id`, `target`, `owner_id` and `target_type`.
- *Replace Composition Tags* upserts an **array** of `{"key": …, "value": …}`
  objects, not the map FerroEHR takes — the same textarea, a different shape.
- *Delete Composition Tag* takes tag **ids** in the body, so the tool looks
  the id of the requested key up with a GET first; a key nothing carries is
  reported as `No tag with key '<key>' on composition <id>` rather than
  passing as a silent success.

## EHR and ehr_status tags (FerroEHR)

FerroEHR also attaches item tags to the EHR as a whole and to each
`ehr_status` version. With a FerroEHR session the EHR page gains *Retrieve
EHR Tags* (the whole-EHR tag index, optionally filtered by `tag_key`,
`tag_value` and `tag_target_path`). *Retrieve EHRStatus Tags*, *Replace
EHRStatus Tags* (paste the tag map as JSON) and *Delete EHRStatus Tag* are
offered on both platforms, and all of them address an `ehr_status` by its
full versioned id (`uuid::origin::checksum`).

## EHR and ehr_status tags (EHRbase)

The `ehr_status` half of that surface exists on EHRbase as well, on the same
experimental root with `ehr_status/{versioned_object_uid}` in the path, and
the three methods are offered there too. The `Status Id` the page asks for is
the `uid/value` of the status — the full `uuid::origin::checksum`, not the
bare UUID — which is what *Retrieve EHRStatus* prints, and the payload is the
array of `{"key": …, "value": …}` objects described above. Whole-EHR tags do
not exist on EHRbase: *Retrieve EHR Tags* stays hidden and the route answers

```
400 EHR-level tags are only supported on FerroEHR; on EHRbase tags belong to a composition or an ehr_status
```

## Loading the payload from a file

Three methods take their payload from a file instead of the keyboard, because
that payload is usually something you already have on disk: *Store Archetype
ADL1.4* on the Archetype page (an `.adl` source file), *Replace EHRStatus Tags*
on the EHR page and *Replace Composition Tags* on the Composition page (a JSON
tag set — the map FerroEHR takes, or the array of `{"key": …, "value": …}`
objects EHRbase takes). The file is read into the same textarea you would type
in, so what you see is what gets sent, and you can still edit it before
submitting. A tag file that is not valid JSON is refused on the spot, naming
the parse error, before any request leaves the browser; an ADL file is sent as
it stands and the server has the last word on whether the archetype is valid.

## EHR subject namespaces (FerroEHR)

FerroEHR deployments may declare pseudonymisation domains in
`[privacy] subject_namespaces`. Once at least one is declared, every
`EHR_STATUS.subject.external_ref` must name one of them and carry a **UUID**
as its id — anything else is refused with `422`. The quickstart stacks in
`ferroehr-compose.yml` and `ferroehr-compose-total.yml` declare the example
namespace `urn:oid:2.999.7.1`; to create EHRs for subjects of your own
domains, list them (comma-separated) when starting the stack:

```
FERROEHR_SUBJECT_NAMESPACES="urn:oid:2.999.7.1,urn:example:mpi" \
docker compose -f ferroehr-compose.yml up -d
```

The subject id must still be a UUID in a declared namespace: that is
FerroEHR's privacy rule (see the [privacy configuration
reference](https://ferroehr.eu/docs/latest/installation/config-privacy.html)),
not a limitation of the tool.

## EHR subject namespaces (EHRbase)

EHRbase declares no list of namespaces and checks nothing against one:
`EHR_STATUS.subject.external_ref` takes any `namespace` and any `id`, and the
tool writes them there as typed, with `type: PERSON` and `scheme: id_scheme`
as the fixed placeholders EHRbase expects around them. The lookup is the
query-parameter form of the openEHR route,
`GET rest/openehr/v1/ehr?subject_id=…&subject_namespace=…`, so both values
travel together and both have to match what the EHR was created with: the
same id under another namespace answers `No EHR with supplied subject
parameters`. That freedom to invent a namespace, and the exactness of the
match, is what FerroEHR's privacy rule above tightens.

## Contribution listing (FerroEHR)

EHRbase has no endpoint to list the CONTRIBUTIONs of an EHR, FerroEHR does.
With a FerroEHR session the Contribution page gains *List Contributions*:
give the EHR id and optionally the `offset`/`fetch` paging parameters, and
the newest contributions come back first.

## Stored queries (FerroEHR)

The AQL page works on both platforms: listing, storing, retrieving and
running stored queries is dispatched to the right backend automatically.
On FerroEHR the formalism is declared with the `query_type` parameter, a
query without an explicit version is stored as `1.0.0`, and named AQL
parameters are bound one per query-string key on GET (instead of a packed
`query_parameters` value) while POST keeps the JSON object.

The **name** a stored query may have also differs. EHRbase has always wanted
the three-part namespace, `org.ehrbase.local::myquery`, and openEHRTool
enforces it on an EHRbase session. FerroEHR follows the released ITS-REST
grammar instead, `[{namespace}::]{query-name}` over `a-z A-Z 0-9 _ . -`, where
the namespace is optional: a plain `query2` is registrable and the server
files it under its own `misc` namespace, so the tool accepts it there too.
Both platforms still reject the name `aql`, which ITS-REST reserves for the
ad-hoc query route, and say so instead of answering with a generic message.

*Insert Query* offers the names already stored in a dropdown (fed by the same
sidebar cache the other query methods use) while still accepting a new one.
A name and version already stored is refused on both platforms — FerroEHR
answers 409 `a stored query 'x' at version '1.0.0' already exists`, EHRbase
409 `Version already exists` — so updating a query means storing **another
version** of it. The page says which versions the name holds and fills the
version field with the next one (`1.0.0` → `1.0.1`), and refreshes the
dropdown after a successful store.

## Stored queries (EHRbase)

On an EHRbase session the same page talks to `definition/query` for the
stored queries and `query/aql` for the ad-hoc one. Three differences are
absorbed by the backend:

- the name must be `namespace::name` with a **three-part** namespace
  (`org.ehrbase.local::myquery`), and the tool refuses anything else with
  that example in the message instead of letting the server be the one to
  object;
- storing sends `PUT definition/query/{name}` with the formalism in `type`
  and `format=RAW`, where FerroEHR declares it as `query_type`;
- named AQL parameters travel as one packed `query_parameters=a=1,b=2`
  string on GET, where FerroEHR takes one query-string key per parameter;
  POST carries the JSON object on both.

Versions work the same way on both servers: EHRbase keeps every version of a
name, so *Retrieve Query Versions by Name* answers the whole list (newest
first, each row with its `q`, `type` and `saved` stamp) and *Delete Stored
Query* on the Admin page needs the name **and** the version.

## Archetype domain (FerroEHR)

The **Archetype** page (sidebar icon, after Demographic) covers FerroEHR's
raw archetype storage under `rest/extensions/v1/definition/archetype`:
list, store, retrieve and delete **ADL 1.4** archetypes (the source text is
posted and served as-is), convert a stored ADL 1.4 archetype to its **ADL 2**
(AOM2) JSON form, list ADL 2 archetypes and count them. The page also covers
the generic **ADL 2 artefact store** (`definition/artefact/adl2`): list,
count and delete ADL 2 artefacts. As everywhere else, the ADL generation is
never inferred: each generation has its own method. With an EHRbase session
the page explains that the domain is FerroEHR-only.

Templates follow the same rule: on FerroEHR the Template page can convert a
stored **ADL 1.4** template into its **ADL 2** (AOM2) JSON form via
`definition/template/adl1.4/{id}/adl2`. The only input is a dropdown of the
ADL 1.4 template ids already stored on the server (the same list *List
Templates* shows, e.g. `vital_signs`) — the template must already be uploaded,
no file is needed. The conversion routes (archetype and template) are served
under the extensions root and require **FerroEHR 5.6.0 or newer**; older
servers answer 404.

The conversion answer is a **report, not an artefact**: `roots` holds one ADL 2
*archetype* source per archetype root the OPT embeds, and `structure` lists the
slot fills that joined them. It is not uploadable as it stands. To go ADL 2
with it: save each `roots[].adl2` to its own `.adls` file and upload them with
*Insert Template (ADL2)* — FerroEHR's `definition/template/adl2` upload takes
any ADL 2 artefact, so archetypes go through the same route, leaf clusters
first — then write the ADL 2 `template` yourself and upload it last. Its id
names the root archetype class (`openEHR-EHR-COMPOSITION.t_x.v1.0.0`, not
`openEHR-EHR-TEMPLATE.…`), and its `definition` binds the slots with
`use_archetype` from the `structure` list. Two refusals are worth expecting:
a converted archetype whose source OPT had no author is rejected under the
default `development` validation profile until you add a
`description / original_author = <["name"] = <"…">>` block, and a template
naming an archetype you have not uploaded yet is rejected once per missing id
(`VARXR`).

*Insert Template (ADL2)* asks FerroEHR with `Prefer: return=representation`,
so a rejected artefact names every failing path instead of only counting
them: the error reads
`the content fails validation at 1 path(s); RESOURCE_DESCRIPTION.Original_author_valid: the description's original_author is empty`.
Note that the root `openEHR-EHR-COMPOSITION.report.v1.0.0` source of such a
conversion is an *archetype*: uploading it stores an ADL 2 artefact (visible
under *List ADL2 Artefacts* on the Archetype page) but it never appears in
*List Templates (ADL2)*, because a template needs its own `t_` id and its own
`use_archetype` bindings. Re-uploading an id that is already stored answers
409 with the id in the message.

## Stored definitions on the right sidebar (FerroEHR)

With a FerroEHR session the right sidebar gains three icons after the party
one, each labelled with what it lists: **ADL2** templates, **1.4** archetypes
and **2.0** archetypes. The template icon the sidebar already had is labelled
**1.4** too, since it lists the ADL 1.4 templates an upload carried — the same
distinction the popup titles make ("Stored ADL 1.4 templates:" against
"Stored ADL 2 templates:"). The version sits inside the icon rather than
beside it: at 25 pixels two similar glyphs are not told apart, and the sidebar
has no room for a caption. They answer the three definition lists FerroEHR keeps
on file — `GET /rsidebar/templates-adl2` (`definition/template/adl2`),
`GET /rsidebar/archetypes-adl14` (`definition/archetype/adl1.4`) and
`GET /rsidebar/archetypes-adl2` (`definition/archetype/adl2`) — cached in
Redis under `key_templates_adl2`, `key_archetypes_adl14` and
`key_archetypes_adl2`. The list endpoints are paged, so the tool asks for the
whole list at once rather than showing the first page and calling it
everything. A template row carries its concept
(`openEHR-EHR-COMPOSITION.t_e_prescription.v1.0.0 # t_e_prescription`), an
archetype row is just its id.

The cache is dropped, not patched, whenever the tool changes a definition:
*Insert Template* (either ADL flavour), *Store* / *Delete Archetype ADL1.4* and
*Delete Artefact ADL2*. An ADL 2 artefact can be a template, an archetype or an
OPT and its id does not say which, so both ADL 2 lists are dropped together.
That costs one request on the next popup open, and is the only way a deleted
definition cannot be offered again.

An empty list is shown as *Nothing stored on this server*, and a refusal shows
the reason FerroEHR gave: an empty popup cannot be told apart from one that
never loaded.

## Stored definitions on the right sidebar (EHRbase)

The four icons every session gets — EHR, Template, Composition, AQL — are
filled from EHRbase's own lists rather than from a record of what the tool
posted, so they show what the server actually holds:

- **EHR**: AQL `SELECT e/ehr_id/value FROM EHR e`, cached in `key_ehrs`;
- **Template**: `GET definition/template/adl1.4?format=JSON`, cached in
  `key_templates`, so only the ADL 1.4 templates an upload carried are listed;
- **Composition**: AQL `SELECT c/uid/value,e/ehr_id/value FROM EHR e CONTAINS
  COMPOSITION c`, one row per composition as `uid # ehrid`, cached in
  `key_compositions`;
- **AQL**: `GET definition/query/`, cached in `key_queries`.

The **Templates ADL2.0** icon sits in the same base menu on an EHRbase session:
the tool asks `definition/template/adl2` and the popup shows what the server
answered, which is the readable form of its `501 Not Implemented` (see *ADL
generations (EHRbase)* above). Its cache is a key of its own,
`key_templates_adl2_ehrbase`, so an EHRbase answer can never be shown to a
FerroEHR session. The three icons only FerroEHR gets — party, ADL 1.4
archetypes and ADL 2 archetypes — are not drawn there, and their routes answer
400: EHRbase has no demographic store to list and no archetype definition list
the tool can read.

A list that cannot be fetched is reported as `Unavailable` in the popup rather
than left blank, and the AQL-backed ones are re-read from the server on the
next open.

## Forms built from the template (both platforms)

The **Form** page turns a template into a data-entry form and posts the
composition the form describes. The field tree comes from the template's
**WebTemplate** (`definition/template/adl1.4/{id}` with
`Accept: application/openehr.wt+json`), because that is what carries the
labels, the value types, the candidate lists of a code phrase and the
cardinality: one field per template element, a select for a code phrase with
candidates, and a `+` / `−` pair on every repeatable element or group (`+`
adds an occurrence, `−` drops the last one together with its values, because
renumbering a middle occurrence would silently move its data). Only the
**ADL 1.4** templates are offered: the WebTemplate JSON exists only for them,
and neither platform serves it for an ADL 2 template (FerroEHR refuses the
content type, EHRbase's ADL 2 route answers 501), which the page reports as
`No WebTemplate returned for template <id>`.

The user chooses what happens to a form, the tool never decides on its own:

| Method | Route | What it does |
| ------ | ----- | ------------ |
| *Create Form* (Post) | `POST /form/?templateid=` | generates the field tree from the template and saves it |
| *Update Form* (Put) | `PUT /form/?templateid=` | regenerates the tree, keeping the values whose element still exists |
| *Run Form* (Run) | `GET /form/?templateid=` | loads a saved form to fill in and post |
| *Delete Form* (Del) | `DELETE /form/?templateid=` | removes the saved form |

`PUT /form/values/?templateid=` stores the values typed into a form and
`GET /form/forms` lists the saved ones, so both dropdowns — the templates the
server stores and the forms the tool stores — are filled from what already
exists rather than asking for a name to type.

A form file outlives the template it was built from, and the two are not on
the same side of the line: the file belongs to the tool, the template to the
platform. **Run Form** and **Update Form** therefore ask the platform whether
that template is still stored and refuse when it is not, with
`Template <id> is not stored on this platform: the form cannot be opened
until the template is uploaded again`. The listing already says which saved
forms have no template on the platform (`template_present: false`), so the
page marks the entry *template missing*, disables the button and shows that
sentence before any request is sent; the route refuses anyway in case the
listing went stale. Deleting a form and saving its values touch only the
tool's own file, so they work without the template. **Create Form** needs the
template too, and there the platform's own 404 is reported in the same words:
`Template <id> is not stored on this platform: there is no WebTemplate to
build the form from`. The listing names a form by its file name, because that
is the id the routes take.

A form is a file of the tool, not of the CDR: one JSON document per template at
`forms/<template_id>.json` (next to `backend-fastapi`), holding the field
tree, the template id and version and the current values. Both platforms
speak the same flat representation, so **one file serves the same template on
EHRbase and on FerroEHR**: only reading the WebTemplate to generate the tree
depends on the platform. `OPENEHRTOOL_FORMS_DIR` relocates that folder, and
the compose files point it at a named volume (`openehrtool-forms`) so the
saved forms survive a rebuild. A template id doubles as a file name, so it is
checked against a strict allowlist before it is used.

Under the generated form, two buttons:

- **save form** stores the values typed into the fields.
- **insert composition** posts the composition through the existing
  `POST /composition/?ehrid=&templateid=&format=flat`, so the form page and
  the Composition page send the same request and get the same answer: the
  composition id on success, the reason the server gave on a refusal.

The flat composition the fields currently describe is printed below the form,
and it is the very object that gets posted. Occurrence indices are written
only on repeatable nodes (`prescription/medication_order:0/narrative`), and
the composition context is written the way the flat format reads it —
`ctx/time`, `ctx/setting`, `ctx/composer_name`, `ctx/composer_id` — plus
`ctx/language` and `ctx/territory`, which the tool always adds because the
template's own `language` and `territory` nodes carry no input of their own.
Two flat-format rules are handled while generating: a `DV_DURATION` becomes
one ISO 8601 field instead of its `|year` / `|month` / `|day` components (the
converter refuses those), and a code phrase's `|other` is marked as mutually
exclusive with `|code`, so filling both warns before the POST instead of
showing the 400 afterwards. Both rules, and the `ctx/` keys above, were
probed against both servers with the same payload (FerroEHR 5.7 and EHRbase
2.38.0): the tree-path spelling of the context is refused by both, so the
form writes the keys the flat grammar names. One element type is out of
reach on EHRbase: its flat converter refuses every spelling of a
`DV_STATE` — the plain path, `|code`, `|value` and `|other` all answer
`Could not consume Parts` — so a template carrying one, as `vcf_report`'s
*Test method / State* does, cannot store that element there. The form still
shows the field, and the refusal says which key the server could not read.

## Terminology domain (FerroEHR)

The **Terminology** page (sidebar icon, after Archetype) covers FerroEHR's
terminology lookup under `rest/extensions/v1/terminology`: list the
terminologies the server knows, retrieve a terminology descriptor, retrieve
a single term (optionally at a given date), run a subsumption test between
two codes (`ref_code` / `candidate`), retrieve a value set and validate a
candidate code against a value set. With an EHRbase session the page
explains that the domain is FerroEHR-only.

The page needs the CDR started with its terminology server on, and both
FerroEHR compose files do that out of the box: they start
[FerroTERM](https://github.com/FerroHEALTH/FerroTERM), the Ferro family's
FHIR terminology server, beside the CDR, point the CDR at it
(`FERROEHR__TERMINOLOGY__ENDPOINT__URL`) and switch on the terminology
extension API (`FERROEHR__API__TERMINOLOGY=true`) — without that flag every
route under `rest/extensions/v1/terminology` answers 404 *terminology API is
disabled*. Out of the box FerroTERM serves the licence-free shaped seed the
ferroehr image carries (two code systems under the reserved `example.test`
domain); the openEHR bundle's own terminologies (`openehr`, `ISO_3166-1`,
...) are served by the CDR itself. FerroTERM's own FHIR API is published at
`http://localhost:8091` for direct queries — 8091, not the upstream
overlay's 8090, because in these stacks 8090 is already FerroPIX's.

To serve a real edition you hold a licence for (SNOMED CT, LOINC, ICD, ...)
instead of the seed, build its index once and start with the index set:

```
FERROTERM_RF2=/path/to/SnomedCT_Release.zip \
  docker compose -f ferroehr-compose.yml --profile terminology-build run --rm ferroterm-build
FERROTERM_INDEX=/data/index \
  docker compose -f ferroehr-compose.yml up -d --wait
```

The index lands in the `ferroehr-ferroterm-index` volume. Licensing is the
operator's: SNOMED CT needs an Affiliate Licence (free in Member countries,
[snomed.org/get-snomed](https://snomed.org/get-snomed)), and the FerroTERM
image itself is BUSL-1.1 — non-commercial production use is free, any other
production use needs a commercial licence.

## Messaging and cohort queries (FerroEHR)

FerroEHR can export and import whole EHRs as openEHR **MESSAGEs** under
`rest/extensions/v1/message` — its own routes, because the released openEHR
REST API publishes no extract or message endpoint at all; EHRbase has no
equivalent. The new **Message**
page (sidebar icon, after Terminology) offers *Export Message* (POST a
MESSAGE asking for data), *Retrieve EHR Export* (GET the whole-EHR export
of an EHR as a MESSAGE), *Import Message* (into a new EHR, or into a given
one via the `ehr_id` query parameter) and *Import Message into EHR* (the
target EHR id travels in the path). With an EHRbase session the page
explains that the domain is FerroEHR-only.

FerroEHR also accepts **cohort AQL**, as its own extension under
`rest/extensions/v1/query/cohort` — not under the openEHR base, where the
same path reads as a stored query called `cohort` and answers 404. The AQL
page gains a *Run Cohort Query* method (FerroEHR sessions only). Its body
is the ad-hoc AQL body plus the cohort the AQL is scoped to:

```json
{
  "q": "SELECT c/uid/value FROM EHR e CONTAINS COMPOSITION c",
  "cohort": [{ "name": "city", "value": "Groningen" }],
  "purpose": "secondary-use",
  "fetch": 100
}
```

`cohort` names predicates the deployment has bound (`city`,
`postcode_area`, `sex`, `age_band`, `organisation`); `subjects` instead
names parties as `{"id": …, "namespace": …}`. A body with neither is
refused by the tool with a message saying what is missing, and anything
the server refuses arrives in the results panel with the server's reason.

That surface is **off by default**: FerroEHR answers 404 *cohort queries
are not configured on this server* until its configuration binds at least
one predicate under `[privacy.cohort.predicates]` or sets
`[privacy.cohort] subjects = true`. The `ferroehr-compose.yml` and
`ferroehr-compose-total.yml` stacks here set `subjects = true`: they run an
IHE patient identity source (`[record] subject_index = "pixm"`), which holds
no party-to-EHR map, so a predicate is refused there and a cohort names its
`subjects` instead — FerroEHR resolves each identifier forward through PIXm
into the pseudonym the EHR's `EHR_STATUS` carries. A stack started from an
older copy of those files keeps answering 404 until the line is added and the
server restarted.

The response is an ordinary result set whose `meta.cohort` block adds `size`,
`served_ehrs`, `suppressed` and the digest of the cohort definition. Below
`privacy.cohort.small_cell_threshold` served EHRs (5 by default) the rows are
withheld and `suppressed` says so: on a small test stack that is the normal
answer for a cohort of one or two EHRs, not a failure. The threshold is a
deployment setting, and `0` turns suppression off — the two FerroEHR stacks
here set it to `0`, since they carry a handful of EHRs and their cohort is
meant to be seen.

## Admin methods (both platforms)

The Admin page is shared: nine methods — *Update Template*, *Delete Template by
Name*, *Delete all Templates*, *Update EHR*, *Delete EHR*, *Delete Stored
Query*, *Delete Directory*, *Delete Composition*, *Update Contribution* — are
offered on either platform, and each one reaches a different root depending on
where the session was logged in.

On **EHRbase** everything lives under one administrative root,
`rest/admin/…`, which the server only serves when it runs with
`ADMIN_API_ACTIVE=true` (the EHRbase stacks here do; `ADMINAPI_ALLOWDELETEALL`
is what lets *Delete all Templates* through):

- `PUT rest/admin/ehr/{ehr_id}` — EHRbase checks the EHR exists and answers
  `{"updated": n}`; the body is accepted but ignored, so the tool sends a
  minimal one rather than pretending to merge anything.
- `DELETE rest/admin/ehr/{ehr_id}`, and the same root for the parts of an EHR:
  `…/ehr/{ehr_id}/directory/{directory_id}` and
  `…/ehr/{ehr_id}/composition/{composition_id}`.
- `PUT` and `DELETE rest/admin/template/{template_id}`, plus
  `DELETE rest/admin/template/all` for the bulk delete.
- `DELETE rest/admin/query/{name}/{version}` — the name **and** the version,
  because EHRbase keeps every version of a name (see *Stored queries
  (EHRbase)* above).
- `PUT rest/admin/ehr/{ehr_id}/contribution?format=XML|JSON`, the one method
  with an **Input Format** radio on the page.
- `GET rest/admin/status`, which backs the server panel.

On **FerroEHR** the same nine methods split across three places: the openEHR
admin sub-path (`rest/openehr/v1/admin/ehr/{ehr_id}`, update and delete), the
extensions admin root (`rest/extensions/v1/admin/…`, where the template and
stored-query deletes live — *Update Template* is a delete plus a fresh upload
of the new source), and the ordinary openEHR route for the composition delete,
which takes the full version uid and keeps the history instead of erasing it.
Three of them have no FerroEHR counterpart, and the tool says so instead of
sending a request that cannot work:

```
400 Contribution update is not supported on FerroEHR
400 Bulk template delete is not supported on FerroEHR: delete templates one by one
400 Admin directory delete is not supported on FerroEHR: use the directory delete with the current version id
```

The last one is a difference of mechanism, not of capability: FerroEHR removes a
directory through the regular EHR-page *Delete Directory* method, which carries
the current version in `If-Match`. Two more EHRbase admin operations are not
offered on either platform: deleting a contribution was removed from EHRbase
itself in 2.0.0, and the EHR merge endpoints are Enterprise-only.

## Admin extensions (FerroEHR)

The FerroEHR extensions API adds an administrative surface (swagger tag
*FerroEHR: Admin*) with no EHRbase equivalent. With a FerroEHR session the
Admin page shows four extra **On what** filters:

- **Party** — *Delete Party* (`DELETE extensions/v1/admin/party/{id}`),
  the ADMIN-tag piece missing from the shared admin routes.
- **Report** — *Retrieve Composition Version Count*, *Retrieve Contribution
  Report*, *Retrieve Contribution Count* and *Retrieve Versioned
  Composition Count*, with optional `a_service` and `time_interval`
  filters (the counts answer `text/plain`).
- **Marks** — access delay (*Retrieve* / *Set* / *Release*), access
  opt-out (*Retrieve* / *Set* / *Reverse*), access restriction and
  restriction (*Retrieve* / *Set* / *Lift*) and the retention policy
  (*Retrieve* / *Set*). The GETs take an EHR id query parameter, the
  mutations post a JSON body.
- **Dump** — *Dump EHRs* and *Load EHRs*: post a JSON selection document
  and receive the dumped/loaded document.

With an EHRbase session these filters and methods stay hidden and the
routes answer `400`. The other FerroEHR admin tags (archive, integrity,
outbox, registers, identifiers) are not covered.

The dashboard info panel also shows the platform and the openEHR
specification version the server declared at login (from its capability
manifest), e.g. `platform: ferroehr`, `restapi_specs_version: 1.1.0`.

# Screenshots

The same tool, photographed on both supported platforms: the first set on an
EHRbase 2.38.0 server, the second on FerroEHR 5.7.0 as started by
`ferroehr-compose.yml`. Each set starts from the same login mask, where the
platform is chosen; the pages that answer differently are noted below.

## EHRbase

The login mask with the platform left on its default, EHRbase:

![Login](./screenshots/ehrbase/Login.png?raw=true "Login")

The dashboard reads the server status and counts what it holds. EHRbase serves
no archetype definition route, so that count is reported as unanswered rather
than as zero:

![Dashboard](./screenshots/ehrbase/Dashboard.png?raw=true "Dashboard")

The four methods of the EHR domain:

![EHR Methods](./screenshots/ehrbase/EHRMethods.png?raw=true "EHR Methods")

The Template domain, which on EHRbase works on ADL 1.4 templates only:

![Template Methods](./screenshots/ehrbase/TemplateMethods.png?raw=true "Template Methods")

The Composition domain:

![Composition Methods](./screenshots/ehrbase/CompositionMethods.png?raw=true "Composition Methods")

The Query domain, ad-hoc and stored AQL:

![Query Methods](./screenshots/ehrbase/QueryMethods.png?raw=true "Query Methods")

The Form domain, one saved form per template, built from the WebTemplate the
server returns:

![Form Methods](./screenshots/ehrbase/FormMethods.png?raw=true "Form Methods")

The Admin domain, the same methods re-run outside a login:

![Admin Methods](./screenshots/ehrbase/AdminMethods.png?raw=true "Admin Methods")

The session log, every call the backend made for this session:

![Session Log](./screenshots/ehrbase/LogPage.png?raw=true "Session Log")

The user popup, opened from the top of the left sidebar, which carries the
Logout button:

![Logout](./screenshots/ehrbase/Logout.png?raw=true "Logout")

The four stored-item popups of the right sidebar: EHRs, ADL 1.4 templates,
compositions and AQL queries, as the tool has seen them:

![Data Windows](./screenshots/ehrbase/DataWindows.png?raw=true "Data Windows")

## FerroEHR

The same login mask, with the platform switched to FerroEHR:

![Login](./screenshots/ferroehr/Login.png?raw=true "Login")

The dashboard of a FerroEHR server, which also answers the archetype count:

![Dashboard](./screenshots/ferroehr/Dashboard.png?raw=true "Dashboard")

The EHR domain, where a subject id and namespace can be given because
FerroEHR asks for them:

![EHR Methods](./screenshots/ferroehr/EHRMethods.png?raw=true "EHR Methods")

The Template domain, which on FerroEHR also reads and writes ADL 2.0
templates:

![Template Methods](./screenshots/ferroehr/TemplateMethods.png?raw=true "Template Methods")

The Composition domain:

![Composition Methods](./screenshots/ferroehr/CompositionMethods.png?raw=true "Composition Methods")

The Query domain, where a stored query name may drop the namespace:

![Query Methods](./screenshots/ferroehr/QueryMethods.png?raw=true "Query Methods")

The Form domain, on the same saved forms:

![Form Methods](./screenshots/ferroehr/FormMethods.png?raw=true "Form Methods")

The Admin domain:

![Admin Methods](./screenshots/ferroehr/AdminMethods.png?raw=true "Admin Methods")

The session log:

![Session Log](./screenshots/ferroehr/LogPage.png?raw=true "Session Log")

The user popup with the Logout button:

![Logout](./screenshots/ferroehr/Logout.png?raw=true "Logout")

The four stored-item popups, here holding FerroEHR ids:

![Data Windows](./screenshots/ferroehr/DataWindows.png?raw=true "Data Windows")

The four popups only FerroEHR offers, which is why their icons appear on a
FerroEHR session: ADL 2.0 templates, the party list, ADL 1.4 archetypes and
ADL 2.0 archetypes:

![Definition Windows](./screenshots/ferroehr/DefinitionWindows.png?raw=true "Definition Windows")


# The API surface

Every route the page calls, as the backend publishes it: `GET /openapi.json`
(OpenAPI 3.1), browsable on `/docs` and `/redoc` — `http://backend.localhost`
in the docker setups, `http://localhost:5000` in the local install. The routes
are grouped by the swagger tag each domain carries.

The **Platform** column says what happens on a session of each kind:

- **both** — the route is dispatched to the right backend automatically;
- **FerroEHR** — on an EHRbase session the route answers `400` naming the
  platform, and the page does not offer the method;
- **EHRbase** — the same on a FerroEHR session, except on the Admin page,
  which shows the same nine methods either way: there the refusal is the
  answer you get for the method FerroEHR lacks.

A note in the route column marks the places where a route exists on both but
one server refuses part of it. `/docs`, `/redoc` and `/openapi.json` are
served by the backend itself and are not part of the list. The schema declares
no security scheme, so the token the page sends in `Authorization: Bearer`
cannot be attached from Swagger UI: `/auth/login` is the one call there that
can actually be run.

**auth**

| Method | Route | Platform |
| ------ | ----- | -------- |
| POST | `/auth/login` | both |
| POST | `/auth/logout` | both |
| GET | `/auth/session` | both |

**dashboard**

| Method | Route | Platform |
| ------ | ----- | -------- |
| GET | `/dashboard` | both |

**rsidebar**

| Method | Route | Platform |
| ------ | ----- | -------- |
| GET | `/rsidebar/archetypes-adl14` | FerroEHR |
| GET | `/rsidebar/archetypes-adl2` | FerroEHR |
| GET | `/rsidebar/compositions` | both |
| GET | `/rsidebar/ehrs` | both |
| GET | `/rsidebar/parties` | FerroEHR |
| GET | `/rsidebar/queries` | both |
| GET | `/rsidebar/templates` | both |
| GET | `/rsidebar/templates-adl2` — answers 501 on EHRbase | both |

**ehr**

| Method | Route | Platform |
| ------ | ----- | -------- |
| POST | `/ehr/` | both |
| POST | `/ehr/ehrstatus` | both |
| PUT | `/ehr/ehrstatus` | both |
| GET | `/ehr/subjectid/{subjectid}/subjectnamespace/{subjectnamespace}` | both |
| POST | `/ehr/subjectid/{subjectid}/subjectnamespace/{subjectnamespace}` | both |
| GET | `/ehr/{ehrid}` | both |
| POST | `/ehr/{ehrid}` | both |
| DELETE | `/ehr/{ehrid}/directory` | both |
| GET | `/ehr/{ehrid}/directory` | both |
| POST | `/ehr/{ehrid}/directory` | both |
| PUT | `/ehr/{ehrid}/directory` | both |
| GET | `/ehr/{ehrid}/ehrstatus` | both |
| GET | `/ehr/{ehrid}/ehrstatus/tags` — EHRbase needs the experimental Item Tag API | both |
| PUT | `/ehr/{ehrid}/ehrstatus/tags` — EHRbase needs the experimental Item Tag API | both |
| DELETE | `/ehr/{ehrid}/ehrstatus/tags/{tagkey}` — EHRbase needs the experimental Item Tag API | both |
| POST | `/ehr/{ehrid}/subjectid/{subjectid}/subjectnamespace/{subjectnamespace}` | both |
| GET | `/ehr/{ehrid}/tags` | FerroEHR |
| GET | `/ehr/{ehrid}/vehrstatus` | both |

**template**

| Method | Route | Platform |
| ------ | ----- | -------- |
| GET | `/template/` — the `adl=adl2` flavour answers 501 on EHRbase | both |
| POST | `/template/` | both |
| GET | `/template/adl14/{templateid}/adl2` | FerroEHR |
| GET | `/template/templates` — the `adl=adl2` flavour answers 501 on EHRbase | both |

**composition**

| Method | Route | Platform |
| ------ | ----- | -------- |
| POST | `/composition/` | both |
| POST | `/composition/batch` | both |
| GET | `/composition/example` — `adl=adl2` is refused on EHRbase | both |
| GET | `/composition/versioned/{compositionid}` | both |
| GET | `/composition/{compositionid}` | both |
| GET | `/composition/{compositionid}/tags` — EHRbase needs the experimental Item Tag API | both |
| PUT | `/composition/{compositionid}/tags` — EHRbase needs the experimental Item Tag API | both |
| DELETE | `/composition/{compositionid}/tags/{tagkey}` — EHRbase needs the experimental Item Tag API | both |
| DELETE | `/composition/{compositionvid}` | both |
| PUT | `/composition/{compositionvid}` | both |

**contribution**

| Method | Route | Platform |
| ------ | ----- | -------- |
| POST | `/contribution/` | both |
| GET | `/contribution/list` | FerroEHR |
| GET | `/contribution/{contributionid}` | both |

**query**

| Method | Route | Platform |
| ------ | ----- | -------- |
| GET | `/query/` | both |
| PUT | `/query/` | both |
| POST | `/query/cohort` | FerroEHR |
| GET | `/query/query` | both |
| GET | `/query/run` | both |
| POST | `/query/run` | both |
| GET | `/query/runstored` | both |
| POST | `/query/runstored` | both |

**demographic**

| Method | Route | Platform |
| ------ | ----- | -------- |
| POST | `/demographic/contribution` | FerroEHR |
| GET | `/demographic/contribution/{contributionid}` | FerroEHR |
| GET | `/demographic/party/{partyid}/reverse_relationships` | FerroEHR |
| POST | `/demographic/party_relationship` | FerroEHR |
| DELETE | `/demographic/party_relationship/{relationshipid}` | FerroEHR |
| GET | `/demographic/party_relationship/{relationshipid}` | FerroEHR |
| PUT | `/demographic/party_relationship/{relationshipid}` | FerroEHR |
| GET | `/demographic/versioned_party/{partyid}` | FerroEHR |
| GET | `/demographic/versioned_party_relationship/{relationshipid}` | FerroEHR |
| POST | `/demographic/{partytype}` | FerroEHR |
| DELETE | `/demographic/{partytype}/{partyid}` | FerroEHR |
| GET | `/demographic/{partytype}/{partyid}` | FerroEHR |
| PUT | `/demographic/{partytype}/{partyid}` | FerroEHR |
| GET | `/demographic/{partytype}/{partyid}/tags` | FerroEHR |
| PUT | `/demographic/{partytype}/{partyid}/tags` | FerroEHR |
| DELETE | `/demographic/{partytype}/{partyid}/tags/{tagkey}` | FerroEHR |

**archetype**

| Method | Route | Platform |
| ------ | ----- | -------- |
| POST | `/archetype/adl14` | FerroEHR |
| GET | `/archetype/adl14/list` | FerroEHR |
| DELETE | `/archetype/adl14/{archetypeid}` | FerroEHR |
| GET | `/archetype/adl14/{archetypeid}` | FerroEHR |
| GET | `/archetype/adl14/{archetypeid}/adl2` | FerroEHR |
| GET | `/archetype/adl2/count` | FerroEHR |
| GET | `/archetype/adl2/list` | FerroEHR |
| GET | `/archetype/artefact/adl2` | FerroEHR |
| GET | `/archetype/artefact/adl2/count` | FerroEHR |
| DELETE | `/archetype/artefact/adl2/{artefactid}` | FerroEHR |

**form**

| Method | Route | Platform |
| ------ | ----- | -------- |
| DELETE | `/form/` | both |
| GET | `/form/` | both |
| POST | `/form/` | both |
| PUT | `/form/` | both |
| GET | `/form/forms` | both |
| PUT | `/form/values/` | both |

**terminology**

| Method | Route | Platform |
| ------ | ----- | -------- |
| GET | `/terminology/list` | FerroEHR |
| GET | `/terminology/{terminologyid}` | FerroEHR |
| GET | `/terminology/{terminologyid}/subsumes` | FerroEHR |
| GET | `/terminology/{terminologyid}/term/{code}` | FerroEHR |
| GET | `/terminology/{terminologyid}/value_set/{valuesetid}` | FerroEHR |
| GET | `/terminology/{terminologyid}/value_set/{valuesetid}/validate` | FerroEHR |

**message**

| Method | Route | Platform |
| ------ | ----- | -------- |
| POST | `/message/export` | FerroEHR |
| GET | `/message/export/{ehrid}` | FerroEHR |
| POST | `/message/import` | FerroEHR |
| POST | `/message/import/{ehrid}` | FerroEHR |

**admin**

| Method | Route | Platform |
| ------ | ----- | -------- |
| PUT | `/admin/contribution/{contributionid}` | EHRbase |
| DELETE | `/admin/ehr/{ehrid}` | both |
| PUT | `/admin/ehr/{ehrid}` | both |
| DELETE | `/admin/ehr/{ehrid}/composition/{compositionid}` — FerroEHR uses the openEHR delete, keeping the history | both |
| DELETE | `/admin/ehr/{ehrid}/directory/{directoryid}` | EHRbase |
| DELETE | `/admin/query` | both |
| GET | `/admin/status` | both |
| DELETE | `/admin/template` | both |
| PUT | `/admin/template` | both |
| DELETE | `/admin/templates` | EHRbase |

**admin-extensions**

| Method | Route | Platform |
| ------ | ----- | -------- |
| GET | `/admin/access-delay` | FerroEHR |
| POST | `/admin/access-delay` | FerroEHR |
| POST | `/admin/access-delay/release` | FerroEHR |
| GET | `/admin/access-opt-out` | FerroEHR |
| POST | `/admin/access-opt-out` | FerroEHR |
| POST | `/admin/access-opt-out/reverse` | FerroEHR |
| GET | `/admin/access-restriction` | FerroEHR |
| POST | `/admin/access-restriction` | FerroEHR |
| POST | `/admin/access-restriction/lift` | FerroEHR |
| POST | `/admin/dump` | FerroEHR |
| POST | `/admin/load` | FerroEHR |
| DELETE | `/admin/party/{partyid}` | FerroEHR |
| GET | `/admin/report/composition_version/count` | FerroEHR |
| GET | `/admin/report/contribution` | FerroEHR |
| GET | `/admin/report/contribution/count` | FerroEHR |
| GET | `/admin/report/versioned_composition/count` | FerroEHR |
| GET | `/admin/restriction` | FerroEHR |
| POST | `/admin/restriction` | FerroEHR |
| POST | `/admin/restriction/lift` | FerroEHR |
| GET | `/admin/retention/policy` | FerroEHR |
| PUT | `/admin/retention/policy` | FerroEHR |

**log**

| Method | Route | Platform |
| ------ | ----- | -------- |
| DELETE | `/log/` | both |
| GET | `/log/` | both |

# Acknowledgments

This work has been partially funded by the following sources:

 <ul>
<li>   the “Total Patient Management” (ToPMa) project (grant by the Sardinian Regional Authority, grant number RC_CRP_077). Intervento finanziato con risorse FSC 2014-2020 - Patto per lo Sviluppo della Regione Sardegna;
<li>the “Processing, Analysis, Exploration, and Sharing of Big and/or Complex Data” (XDATA) project (grant by the Sardinian Regional Authority).  -->
