# Relay Backend

Tiny server that the Relay desktop app pings so you can see how many
people have installed it, how many are active, and remotely turn the app
on/off if you ever need to (e.g. you want to pull it back, or push a
"please update" message later).

## Deploy it (free, ~5 minutes)

1. Push this `relay-backend` folder to its own GitHub repo (separate
   from your main app repo is cleanest).
2. Go to https://render.com, sign up free, click **New → Web Service**,
   connect that repo.
3. Render will detect `render.yaml` automatically. It will:
   - install `requirements.txt`
   - start the server with `gunicorn app:app`
   - generate a random `ADMIN_SECRET` for you automatically
4. Once deployed, copy your service URL — it'll look like:
   ```
   https://relay-backend-xxxx.onrender.com
   ```
5. Copy your `ADMIN_SECRET` from Render's dashboard → Environment tab.
   You'll need it to check stats or use the kill switch. **Keep it
   private — don't put it in the desktop app.**

> Free tier note: Render's free web services sleep after inactivity and
> take ~30-50 seconds to wake on the next request. Fine for this use
> case (the app just fires a ping in the background), but worth knowing.

## Check your stats

```bash
curl -H "X-Admin-Secret: your-secret-here" https://your-app.onrender.com/admin/stats
```

Returns total installs, active in the last 24h/7d, and the 50 most
recently active installs.

## Turn the app off remotely (kill switch)

```bash
curl -X POST https://your-app.onrender.com/admin/kill-switch \
  -H "X-Admin-Secret: your-secret-here" \
  -H "Content-Type: application/json" \
  -d '{"enabled": false}'
```

Set `"enabled": true` to turn it back on. Apps check this once on
startup — so existing running sessions won't be interrupted mid-use,
but the *next* launch will respect it.

## Data stored

Just an anonymous install ID (randomly generated, not tied to any
personal info), first-seen/last-seen timestamps, ping count, and app
version. No messages, no chat content, nothing else. Worth stating this
plainly to your users in the app's about screen or README.
