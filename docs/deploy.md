# Deploy

[Back to the README](../README.md)

Psanter can also run on a server, open to the internet over HTTPS. You don't need this to check the project: [Run](../README.md#run) is enough. Mine runs at https://psanter.duckdns.org, on a free Oracle Cloud server (Always Free: an Ampere A1 with 2 CPUs, 12 GB and Ubuntu 24.04) under a free [DuckDNS](https://www.duckdns.org) name, so it costs nothing. I update it by hand after each merge ([Update the server](#update-the-server)). Ask AI there uses Gemini's `gemini-3.5-flash-lite`, on the free tier ([below](#the-model-on-the-server)). Oracle asks for a card at sign-up, but charges only after an upgrade to Pay As You Go.

`compose.deploy.yaml` goes on top of `compose.yaml`, which stays as it is, and changes four things:

- **Caddy** (`deploy/Caddyfile`) answers on ports 80 and 443. It gets a free certificate for the server's name from Let's Encrypt and renews it, sends `http://` on to `https://`, tells browsers to keep to HTTPS for a year (HSTS), and forwards every request to the page's nginx. The certificate stays in the volume `psanter_caddy-data`.
- The sign-in cookie is `Secure`: browsers send it over HTTPS only.
- Every container starts again by itself, after a crash or when the server reboots.
- Nothing else is reachable from outside: the backend and the page still listen on the server's own `127.0.0.1`, and the AI service on no port.

The server needs Docker with Compose v2.24 or newer, ports 80 and 443 open to the internet (on Oracle Cloud: ingress rules for TCP 80 and 443 in the subnet's security list), and a name that points at its public address (on DuckDNS: the name's "current ip"). The CI job `deploy (behind Caddy, over HTTPS)` starts the stack with both files on every push to `main` and every pull request, and checks it from outside, as a visitor.

## Deploy for the first time

On your computer, from the repository root, on an up-to-date `main`. Set these two for the commands below, with your own values:

```bash
server=ubuntu@<public IP>   # the server's login
key=~/.ssh/<key>            # the SSH key you made for it
```

1. Copy the code to `~/psanter` on the server. `git archive` sends only the files committed in this commit, so no `.env`, `.venv` or `node_modules`:

   ```bash
   git archive --prefix=psanter/ HEAD | ssh -i "$key" "$server" tar -x
   ```

2. On the server, write its settings. Sign in with `ssh -i "$key" "$server"`, then:

   ```bash
   cd psanter
   nano .env        # type the two lines below, then Ctrl+O, Enter, Ctrl+X
   chmod 600 .env   # only you can read it
   ```

   ```text
   COMPOSE_FILE=compose.yaml:compose.deploy.yaml
   SITE_ADDRESS=<name>.duckdns.org
   ```

   `COMPOSE_FILE` makes every `docker compose` command in this folder use both files. Until you add a model ([below](#the-model-on-the-server)), Ask AI uses `TestModel`.

3. Still on the server, start it:

   ```bash
   docker compose up --build -d --wait   # ends with four "Healthy" lines
   ```

   The first build takes several minutes on the server's 2 CPUs. Then Caddy asks Let's Encrypt for the certificate, which takes seconds; `docker compose logs caddy | grep "certificate obtained"` shows it arrived.

4. From your computer:

   ```bash
   curl -I http://<name>.duckdns.org            # 308, with location: https://<name>.duckdns.org/
   curl https://<name>.duckdns.org/health       # {"status":"ok"}  the page's nginx
   curl https://<name>.duckdns.org/api/health   # {"status":"ok"}  the backend
   ```

   Then open `https://<name>.duckdns.org`.

## Update the server

After a pull request is merged, on your computer, with `server` and `key` set as above:

```bash
git switch main && git pull --ff-only
git archive --prefix=psanter/ HEAD | ssh -i "$key" "$server" tar -x
ssh -i "$key" "$server" "cd psanter && docker compose up --build -d --wait"
```

Compose rebuilds what changed and recreates those containers, so Psanter is off for a few seconds. The accounts, the presets and the certificate stay in their volumes. A file deleted from the repository stays on the server until you delete it there.

## The model on the server

Gemini's free tier costs nothing. Make the key in [Google AI Studio](https://aistudio.google.com/apikey), in a project with no billing account, so nothing can ever be charged. Add two lines to the server's `.env`, with a model that AI Studio offers on the free tier, then run `docker compose up -d --wait` there:

```text
AI_MODEL=google:<model-id>
GOOGLE_API_KEY=<your key>
```

Only the AI service receives the key. On the free tier, Google's [terms](https://ai.google.dev/gemini-api/terms) let it use what is sent to improve its products, so type nothing private into Ask AI. It sends the description (after the guard), the agent's instructions and the list of moods, never a username or a preset. The free tier allows `gemini-3.5-flash-lite` 15 requests a minute, for everyone who uses the site together, and a suggestion takes 2 or 3. Past the free tier's limits, Ask AI says the AI service is not available right now, and everything else works. Google's page https://ai.dev/rate-limit shows the current usage.

## Look after it

On the server, in `~/psanter`, the commands from [Run](runbook.md#the-compose-stack) work as they are: `docker compose ps`, `docker compose logs -f caddy`, and the backup. To copy a backup to your computer: `scp -i "$key" "$server":psanter/backup.db .`

Never run `docker compose down -v` on the server. It deletes every account and preset, and the certificate, and Let's Encrypt issues the same name only 5 certificates a week.

<details>
<summary>Known limits of the server</summary>

- One server runs one copy of each service: while it updates or reboots, Psanter is off.
- The server's processor is ARM (the Ampere A1), and CI checks the deploy files on an x86 machine only. The images build on both from the same Dockerfiles.
- Oracle may stop an Always Free server that stays almost idle for 7 days. Start it again in the Oracle Cloud console (Compute, Instances, Start); the containers start with it.
- Nothing backs up the accounts and presets by itself: only the copies you make.
- Caddy's official image runs as root inside its container, unlike the three services, though with no Linux capabilities.
- Gemini's free tier is shared by every visitor: past about 5 suggestions in a minute, Ask AI says "not available" until the minute is over. Someone who keeps asking can use up the free requests for everyone, but can't make them cost anything.

</details>
