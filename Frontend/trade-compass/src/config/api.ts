/**
 * Backend API base URL.
 * - Local: use VITE_API_URL in .env.local or leave unset → defaults to http://localhost:8000
 * - Vercel: set VITE_API_URL in Project → Settings → Environment Variables to your backend URL
 */
export const API_BASE = import.meta.env.VITE_API_URL ?? "http://localhost:8000";
