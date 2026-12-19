# What you do in your own accounts

Everything else is in the repo. Never paste a key into a chat, an issue or a commit; type
it only into the provider's own page or a hidden terminal prompt.

**Browser only** means the step needs a provider's website. **Terminal OK** gives a
command you can run in PowerShell instead.

## 1. Render: the API (browser only)
1. Go to https://dashboard.render.com and sign in with GitHub.
2. Click **New +** (top right), then **Blueprint**.
3. Under **Connect a repository**, click **Configure account** if `Heidns/complics` isn't
   listed. Allow Render access to that repository and select it.
4. Render reads `render.yaml` and shows one service, **complics-api** (Docker, Free,
   Singapore). Enter a Blueprint name such as `complics`.
5. Render asks for the values marked secret:
   - `GROQ_API_KEY`: your Groq key.
   - `GEMINI_API_KEY`: your Gemini key.
   - `CORS_ORIGINS`: enter `http://localhost:5173` for now. You change it in step 3.3.
   - `LANGFUSE_PUBLIC_KEY` / `LANGFUSE_SECRET_KEY`: leave empty unless you use Langfuse.
6. Click **Apply**. The first build takes a few minutes. When the service shows **Live**,
   copy its URL from the top of the service page, e.g. `https://complics-api.onrender.com`.
7. Check it: open `<that URL>/health` in a browser. It should show `{"status":"ok",...}`.
   Then open `<that URL>/version`; `embedder` should be `gemini:gemini-embedding-001@768`.

## 2. Cloudflare Pages: the website (browser only)
1. Go to https://dash.cloudflare.com and sign in.
2. Open **Workers & Pages** in the left menu, click **Create**, choose the **Pages** tab,
   then **Connect to Git**.
3. Connect GitHub if asked, allow access to `Heidns/complics`, select it and click
   **Begin setup**.
4. Fill in:
   - **Project name:** `complics` (the site becomes `https://complics.pages.dev` if the
     name is free).
   - **Production branch:** `main`.
   - **Framework preset:** `None`.
   - **Build command:** `pnpm build`.
   - **Build output directory:** `dist`.
   - **Root directory (advanced):** `apps/web`.
5. Under **Environment variables (advanced)**, add:
   - `VITE_API_URL` = the Render URL from step 1.6, with no trailing slash.
   - `NODE_VERSION` = `22`.
   - `PNPM_VERSION` = `10.34.10`.
6. Click **Save and Deploy**. When it finishes, copy the site URL.
   - If the build log says pnpm is missing, change the build command to
     `npx pnpm@10.34.10 install --frozen-lockfile && npx pnpm@10.34.10 build` and redeploy.

## 3. Connect them (browser only)
1. In Render, open **complics-api**, then **Environment**.
2. Edit `CORS_ORIGINS` and set it to the Pages URL from step 2.6, e.g.
   `https://complics.pages.dev`, with no trailing slash.
3. Click **Save, rebuild, and deploy**.
4. Open the Pages URL. The numbers and examples load at once. Then ask a question of your
   own. The first one after a quiet spell can take up to a minute while Render wakes up.

## 4. GitHub (terminal OK)
**Actions secrets** are used by the nightly answer eval; it skips cleanly without them.
- **In the browser:** go to repository **Settings**, then **Secrets and variables**,
  then **Actions**, then **New repository secret**. Add `GROQ_API_KEY` and
  `GEMINI_API_KEY`.
- **In a terminal:** run each command; `gh` prompts for the value without showing it.
  ```powershell
  gh secret set GROQ_API_KEY --repo Heidns/complics
  ```
  ```powershell
  gh secret set GEMINI_API_KEY --repo Heidns/complics
  ```

**Allow Actions to open PRs** (needed by the monthly source check):
- **In the browser:** go to repository **Settings**, then **Actions**, then **General**.
  Under **Workflow permissions**, tick **Allow GitHub Actions to create and approve pull
  requests**, then click **Save**.
- **In a terminal:**
  ```powershell
  gh api -X PUT repos/Heidns/complics/actions/permissions/workflow -f default_workflow_permissions=read -F can_approve_pull_request_reviews=true
  ```

## 5. Langfuse (optional, browser only)
1. Sign up at https://cloud.langfuse.com and create a project.
2. Open the project's **Settings**, then **API Keys**, then **Create new API keys**.
3. In Render, open **complics-api**, then **Environment**. Set `LANGFUSE_PUBLIC_KEY` and
   `LANGFUSE_SECRET_KEY`, then save and deploy. For a region other than the default EU
   cloud, also add `LANGFUSE_HOST`.

## 6. Demo GIF (optional)
Record the landing page, then an example question, then expanding a source. Save it as
`docs/demo.gif`, under about 5 MB, and uncomment the image line near the top of
`README.md`.
