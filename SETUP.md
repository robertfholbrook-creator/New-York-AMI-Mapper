# Setting up automatic updates

This guide takes about 20 minutes, once. After that, a GitHub Action checks HUD every Monday and publishes any new figures. Every copy of the map loads them on its next page view, wherever it's hosted.

## How it works

```
HUD USER API ──► GitHub Action (every Monday) ──► docs/ny-ami-data.json on GitHub Pages
                 runs build/build_map.py                     │
                 checks the data before publishing           ▼
                                               every copy of the map, on any site,
                                               loads this file when a viewer opens it
```

- **The Action** runs `build/build_map.py`. The script pulls HUD's income limits for all 62 counties, groups them into HUD's areas, checks the result, and writes two files to the `docs` folder:
  - `ny-ami-data.json`: the update feed.
  - `index.html`: the map, with a saved copy of the data built in.
- **GitHub Pages** serves the `docs` folder at a public address, for example `https://YOUR-NAME.github.io/ny-ami-map/`.
- **The map** loads the feed when a viewer opens it. The year in the title, the shading, the color key, the tables and the footer all come from the feed. If the feed can't be reached, the map uses its saved copy and says so under the area table.
- **Your HUD token** is a GitHub secret. Only the Action can read it. It isn't in the map or the feed.

## 1. Create the repository

1. Sign in at [github.com](https://github.com), or create a free account.
2. Click **New repository**:
   - Name: for example `ny-ami-map`. The name becomes part of the feed's address.
   - Visibility: **Public**. GitHub Pages is free for public repositories. The token stays private either way.
   - Leave "Add a README" unchecked; this folder already has one.
3. Upload this folder. Either:
   - **GitHub Desktop** (no command line): File → Add local repository → choose this folder → Publish repository. Untick "Keep this code private".
   - **Command line:** run these in this folder. Replace `YOUR-NAME` with your GitHub user name.

```bash
git add -A
```

```bash
git commit -m "NY AMI map with weekly HUD updates"
```

```bash
git branch -M main
```

```bash
git remote add origin https://github.com/YOUR-NAME/ny-ami-map.git
```

```bash
git push -u origin main
```

`.gitignore` keeps `hud_token.txt` and your working files (`.docx`, `.pdf`) out of the repository. Before your first push, check that `hud_token.txt` isn't in the list of files being uploaded.

## 2. Add your HUD token as a secret

1. In the repository: **Settings → Secrets and variables → Actions → New repository secret**.
2. Name: `HUD_TOKEN`. Secret: paste the contents of `hud_token.txt`.
3. Click **Add secret**. GitHub hides it from everyone, including in the Action's logs.

## 3. Turn on GitHub Pages

1. **Settings → Pages**.
2. Under "Build and deployment": Source **Deploy from a branch**, Branch **main**, folder **/docs**. Click **Save**.
3. After a minute, the page shows the site's address, for example `https://YOUR-NAME.github.io/ny-ami-map/`.

## 4. Run the update once by hand

1. Open the **Actions** tab. If GitHub asks, click to enable workflows.
2. Choose **Update HUD data → Run workflow → Run workflow**.
3. The run takes about two minutes, most of it waiting between HUD requests. A green check means it published.

This first run also builds the feed's address into `docs/index.html`, so copies downloaded after this point know where to find updates.

**Check it:** open `https://YOUR-NAME.github.io/ny-ami-map/ny-ami-data.json`. You should see the data, including `"checked"` with today's date. Then open `https://YOUR-NAME.github.io/ny-ami-map/` to see the map.

## 5. Give the map to clients

Clients can use either option. Both update automatically.

- **Host the file on their own site:** download `https://YOUR-NAME.github.io/ny-ami-map/` (in the browser: File → Save Page As, "HTML only"), rename it `ny-ami-map.html`, and upload it to their site. You can also download `docs/index.html` from the repository after the first Action run. Embed it on their page with an iframe:

```html
<iframe src="https://CLIENT-SITE/ny-ami-map.html" title="New York AMI map" style="width:100%;height:1400px;border:0"></iframe>
```

- **Embed your hosted copy:** use the same iframe with `src="https://YOUR-NAME.github.io/ny-ami-map/"`. Nothing to upload, but the map is served from your GitHub address.

Add `?theme=dark` to the address for the dark version.

**Give clients a copy downloaded after step 4.** A copy built before the feed's address existed only shows its saved figures.

## The schedule

The schedule is in `.github/workflows/update-data.yml`:

```yaml
schedule:
  - cron: "23 10 * * 1"   # Mondays, 10:23 UTC
```

- **Change it:** edit that line. The five fields are minute, hour, day of month, month, day of week, in UTC. For example, `"0 11 1 * *"` runs at 11:00 UTC on the 1st of each month. [crontab.guru](https://crontab.guru) translates them.
- **Weekly is a good default.** HUD usually publishes new limits in April or May and sometimes issues corrections. A weekly check costs nothing on a public repository.
- **Every run commits.** Each run records the date it checked in `"checked"` in the feed. The map shows that date under the area table. The weekly commit also keeps the repository active; GitHub pauses scheduled Actions in public repositories with no activity for 60 days. If it is ever paused, GitHub emails you, and the Actions tab has a button to turn it back on.
- **Run it any time** from the Actions tab (step 4).

## When something goes wrong

The script checks HUD's data before writing anything. It stops if:
- any of the 62 counties is missing or listed in two areas;
- a limit is missing or isn't a positive number;
- limits don't rise from 30% to 50% to 80%, or with household size;
- a median income is out of range;
- HUD's year goes backward.

If a check fails or HUD can't be reached, the run fails, nothing is published, and the map keeps showing last week's data. GitHub emails you about failed scheduled runs (the address on your GitHub account). Open the failed run on the Actions tab; the log says which check failed.

Common causes:
- **401 or 403 from HUD:** the token expired or was revoked. Create a new token at [HUD USER](https://www.huduser.gov/portal/dataset/fmr-api.html) and update the `HUD_TOKEN` secret (Settings → Secrets and variables → Actions).
- **Push rejected or permission denied:** Settings → Actions → General → Workflow permissions → **Read and write permissions**.
- **HUD changed its API:** the log shows a `KeyError` or similar. `build/build_map.py` needs updating; [HUD-API.md](HUD-API.md) lists every field the script reads.

## What still needs a person

The Action handles HUD's yearly figures and any change in how HUD groups counties. These need an edit to `src/ny-ami-map.template.html`:
- NYC HPD changes its percentages (the 20%–175% columns) or its method.
- You want to change the 120% level, or the page's wording.

After editing the template, commit the change. The next run (or a manual run) rebuilds the page. To build on your own computer instead, see [HUD-API.md](HUD-API.md#building-on-your-own-computer).
