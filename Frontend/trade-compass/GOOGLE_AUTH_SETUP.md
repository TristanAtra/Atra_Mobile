# Google Auth Setup (Vercel + Render)

This frontend supports two Google sign-in entry points backed by **Supabase Auth**:

- **"Continue with Google" button** on `/login` and `/signup` — standard OAuth redirect
- **Google One Tap** on `/login` and `/signup` — auto-prompt when `VITE_GOOGLE_CLIENT_ID` is set

The backend (Render) does **not** need a separate Google integration. It continues to validate the Supabase JWT the frontend sends after sign-in. Google tokens never reach the backend directly.

## Architecture overview

```
User clicks "Continue with Google"
  → Frontend calls supabase.auth.signInWithOAuth({ provider: "google" })
  → Browser redirects to Google consent screen
  → Google redirects back to Supabase callback URL
  → Supabase exchanges code for tokens, creates/updates user
  → Supabase redirects to your frontend /app with session
  → Frontend sends Supabase JWT on every API call (Bearer token)
  → Backend (Render) validates the JWT — no Google-specific logic needed
```

## Step-by-step setup

### 1. Google Cloud — Create an OAuth 2.0 client

1. Go to [Google Cloud Console](https://console.cloud.google.com/).
2. Select or create a project.
3. Navigate to **Google Auth Platform** (or **APIs & Services > Credentials**).
4. Configure the **OAuth consent screen** (branding, app name, support email).
5. Create credentials → **OAuth client ID** → type **Web application**.
6. Under **Authorized JavaScript origins**, add ALL of these:
   - `http://localhost:8080` (local dev)
   - Your Vercel production URL, e.g. `https://your-app.vercel.app`
   - Any custom domain if applicable, e.g. `https://app.yourdomain.com`
7. Under **Authorized redirect URIs**, add the Supabase callback URL:
   - Find it in **Supabase Dashboard → Authentication → Providers → Google** → "Callback URL (for OAuth)"
   - It looks like: `https://YOUR_PROJECT_REF.supabase.co/auth/v1/callback`
8. Save. Copy the **Client ID** and **Client Secret**.

### 2. Supabase — Enable Google provider

1. Open **Supabase Dashboard → Authentication → Providers → Google**.
2. Toggle **Enable Sign in with Google**.
3. Paste the **Google Client ID** from step 1.
4. Paste the **Google Client Secret** from step 1.
5. Save.

### 3. Supabase — Configure redirect URLs

1. Open **Supabase Dashboard → Authentication → URL Configuration**.
2. **Site URL**: set to your primary frontend URL.
   - For production: your Vercel URL (e.g. `https://your-app.vercel.app`)
   - For local dev: `http://localhost:8080`
3. **Redirect URLs** — add ALL of these:
   - `http://localhost:8080/app`
   - `https://your-app.vercel.app/app`
   - Any custom domain variant: `https://app.yourdomain.com/app`

The frontend code uses `redirectTo = ${window.location.origin}/app`, so each origin's `/app` route must be listed.

### 4. Vercel — Set frontend environment variables

In **Vercel Dashboard → Your Project → Settings → Environment Variables**, add:

| Variable | Value | Required |
|----------|-------|----------|
| `VITE_SUPABASE_URL` | `https://YOUR_PROJECT_REF.supabase.co` | Yes |
| `VITE_SUPABASE_ANON_KEY` | Your Supabase anon/public key | Yes |
| `VITE_API_URL` | Your Render backend URL, e.g. `https://your-api.onrender.com` | Yes |
| `VITE_GOOGLE_CLIENT_ID` | The Google OAuth Client ID from step 1 | Yes (for One Tap) |

Notes:
- `VITE_GOOGLE_CLIENT_ID` enables the Google One Tap prompt. If omitted, One Tap will not initialize but the "Continue with Google" button still works.
- Set these for the appropriate environment scope in Vercel (Production, Preview, Development).
- After adding or changing env vars in Vercel, **redeploy** for them to take effect.

### 5. Render — Backend environment variables (no changes needed for Google)

The backend validates Supabase JWTs only. Verify these existing env vars are set in **Render Dashboard → Your Service → Environment**:

| Variable | Value | Required |
|----------|-------|----------|
| `SUPABASE_JWT_SECRET` | From Supabase Dashboard → Project Settings → API → JWT Secret | Yes |
| `SUPABASE_URL` | `https://YOUR_PROJECT_REF.supabase.co` | Yes |
| `SUPABASE_SERVICE_ROLE_KEY` | From Supabase Dashboard → Project Settings → API | If using analytics logging |
| `CORS_ORIGINS` | Your Vercel URL(s), comma-separated, e.g. `https://your-app.vercel.app,http://localhost:8080` | Yes |

**No Google-specific env vars are needed on Render.** The backend never talks to Google directly.

### 6. Local development setup

Create `Frontend/trade-compass/.env.local`:

```env
VITE_SUPABASE_URL=https://YOUR_PROJECT_REF.supabase.co
VITE_SUPABASE_ANON_KEY=YOUR_SUPABASE_ANON_KEY
VITE_API_URL=http://localhost:8000
VITE_GOOGLE_CLIENT_ID=YOUR_GOOGLE_WEB_CLIENT_ID
```

Start the frontend (`npm run dev` from `Frontend/trade-compass/`). Vite runs on `http://localhost:8080`.

### 7. Verify the standard Google OAuth flow

1. Open `http://localhost:8080/login` (or your Vercel URL in production).
2. Click **Continue with Google**.
3. Complete the Google sign-in.
4. Confirm you land on `/app` with an active session.
5. Repeat from `/signup` to verify both pages.

### 8. Verify Google One Tap

One Tap requires:
- `VITE_GOOGLE_CLIENT_ID` is set
- No active Supabase session
- Google allows the prompt (not suppressed by the browser)

Test steps:
1. Sign out of the app.
2. Navigate to `/login` or `/signup`.
3. Wait for the One Tap prompt to appear.
4. Complete the prompt.
5. Confirm you land on `/app` with a session.

## Production deployment checklist

- [ ] Google Cloud OAuth client has your Vercel production URL in **Authorized JavaScript origins**
- [ ] Google Cloud OAuth client has the Supabase callback URL in **Authorized redirect URIs**
- [ ] Google provider is **enabled** in Supabase
- [ ] Supabase **Redirect URLs** include `https://your-app.vercel.app/app`
- [ ] Supabase **Site URL** is set to your Vercel production URL
- [ ] Vercel env vars: `VITE_SUPABASE_URL`, `VITE_SUPABASE_ANON_KEY`, `VITE_API_URL`, `VITE_GOOGLE_CLIENT_ID` are set for **Production**
- [ ] Render env vars: `SUPABASE_JWT_SECRET`, `SUPABASE_URL`, `CORS_ORIGINS` (includes Vercel URL) are set
- [ ] Test with a user whose email is in `allowed_emails`
- [ ] Redeploy both Vercel and Render after env var changes

## Important: allowed_emails gate

This app has an **allowlist gate** after authentication:

- Google sign-in can succeed (user gets a valid Supabase session)
- But `/app` checks the `allowed_emails` table
- Users not on the allowlist are redirected to `/not-authorized`

If a user authenticates with Google but cannot access the app, add their Google email to `allowed_emails` in Supabase.

## Troubleshooting

### `Unsupported provider: provider is not enabled`

Google provider is not enabled in Supabase. Enable it at **Supabase Dashboard → Authentication → Providers → Google**.

### OAuth redirects to the wrong URL / returns an error

Supabase redirect URL configuration is incomplete. Verify that `https://your-vercel-url.vercel.app/app` is listed in **Supabase → Authentication → URL Configuration → Redirect URLs**.

### Google One Tap does not appear

- `VITE_GOOGLE_CLIENT_ID` is not set or is incorrect
- You already have an active session (sign out first)
- Browser/Google has suppressed the prompt (try incognito)
- Your current origin is not in the Google OAuth client's **Authorized JavaScript origins**

### User authenticates but lands on `/not-authorized`

The user's email is not in the `allowed_emails` table. Add it in Supabase.

### CORS errors when calling the backend

`CORS_ORIGINS` on Render does not include your frontend origin. Add your Vercel URL to the `CORS_ORIGINS` env var on Render (comma-separated if multiple origins).
