# Free public demo (text calls)

This puts the MIVA test page online so people can try a booking conversation by typing.

**What it is:** one container with the gateway, the mock appointment backend and a
throwaway PostgreSQL. All data is synthetic and is wiped on every restart. It is **not**
connected to MediVault, has no speech models (text mode only) and has no phone numbers.
Do not let anyone type real patient details into it.

## Deploy on Render (free plan, no card)

1. Sign in at <https://render.com> with GitHub.
2. Open <https://render.com/deploy?repo=https://github.com/sunildhakad01/miva> (or
   Dashboard → New → Blueprint → pick this repo). Render reads `render.yaml`.
3. Click **Apply**. The first build takes a few minutes.
4. In the service's **Environment** tab, copy `MIVA_CONSOLE_KEY`. Share it only with testers.
5. Open `https://<service>.onrender.com/test-client`, paste the key into "Console key",
   choose a language and type, e.g. "I want to see a cardiologist tomorrow at 11".

Free-plan limits (Render): 0.1 CPU, 512 MB RAM, and the service sleeps when idle, so the
first request after a pause can take about a minute. Each push to `main` redeploys.

## Run the same container locally

```sh
docker build -f infrastructure/demo/Dockerfile -t miva-demo .
docker run --rm -p 8000:8000 -e MIVA_CONSOLE_KEY="$(openssl rand -hex 24)" miva-demo
# then open http://localhost:8000/test-client
```

## Safety

- `MIVA_ENV=demo` refuses to start without a random 32+ character console key.
- PostgreSQL and the mock backend listen on 127.0.0.1 inside the container only.
- The mock backend refuses to start when `MIVA_ENV=production`.

## If a deploy fails

Each push to `main` starts a new deploy by itself (`autoDeployTrigger: commit`). To retry
without a push: service page → **Manual Deploy** → **Deploy latest commit**. The service's
**Logs** tab shows lines starting with `[start]`; a database or mock-backend failure prints
its own log there. The gateway binds `$PORT` first, so Render's port and health checks
do not wait for the database.
