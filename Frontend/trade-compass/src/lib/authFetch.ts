import { supabase } from "@/lib/supabase";
import { API_BASE } from "@/config/api";

/**
 * Authenticated fetch wrapper.
 *
 * Automatically attaches the current Supabase session JWT as a
 * `Bearer` token in the `Authorization` header.  If the session has
 * expired it attempts a silent refresh first; if that also fails it
 * redirects to `/login`.
 *
 * @param path  - API path **without** the base URL (e.g. `/market-data/AAPL/1%20hour`)
 * @param options - Standard `RequestInit` options (method, body, signal, etc.)
 * @returns The raw `Response` object (caller should check `.ok` as usual)
 */
export async function authFetch(path: string, options: RequestInit = {}): Promise<Response> {
  // 1. Try to get the current session
  let {
    data: { session },
  } = await supabase.auth.getSession();

  // 2. If expired / missing, attempt a silent refresh
  if (!session) {
    const { data } = await supabase.auth.refreshSession();
    session = data.session;
  }

  // 3. If still no session the user is truly unauthenticated
  if (!session?.access_token) {
    window.location.href = "/login";
    throw new Error("Not authenticated – redirecting to login");
  }

  // 4. Merge the Authorization header with any caller-supplied headers
  const headers = new Headers(options.headers);
  headers.set("Authorization", `Bearer ${session.access_token}`);

  const response = await fetch(`${API_BASE}${path}`, {
    ...options,
    headers,
  });

  // 5. If the backend rejects the token, sign out and redirect
  if (response.status === 401) {
    await supabase.auth.signOut();
    window.location.href = "/login";
    throw new Error("Session expired – redirecting to login");
  }

  return response;
}
