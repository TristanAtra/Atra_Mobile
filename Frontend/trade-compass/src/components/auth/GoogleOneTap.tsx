import { useEffect } from "react";
import { useNavigate } from "react-router-dom";
import { toast } from "sonner";
import { useAuth } from "@/contexts/AuthContext";
import { logger } from "@/lib/logger";

declare global {
  interface Window {
    google?: GoogleNamespace;
  }
}

type GoogleCredentialResponse = {
  credential?: string;
};

type GoogleNamespace = {
  accounts: {
    id: {
      initialize: (options: {
        client_id: string;
        callback: (response: GoogleCredentialResponse) => void | Promise<void>;
        nonce?: string;
        use_fedcm_for_prompt?: boolean;
        auto_select?: boolean;
        cancel_on_tap_outside?: boolean;
      }) => void;
      prompt: () => void;
      cancel: () => void;
    };
  };
};

const GOOGLE_CLIENT_SCRIPT_ID = "google-identity-services";
const googleClientId = import.meta.env.VITE_GOOGLE_CLIENT_ID as string | undefined;

async function generateGoogleNonce(): Promise<{ rawNonce: string; hashedNonce: string }> {
  const nonce = btoa(String.fromCharCode(...crypto.getRandomValues(new Uint8Array(32))));
  const encodedNonce = new TextEncoder().encode(nonce);
  const hashBuffer = await crypto.subtle.digest("SHA-256", encodedNonce);
  const hashedNonce = Array.from(new Uint8Array(hashBuffer))
    .map((value) => value.toString(16).padStart(2, "0"))
    .join("");

  return { rawNonce: nonce, hashedNonce };
}

function ensureGoogleScript(): Promise<void> {
  if (window.google?.accounts?.id) {
    return Promise.resolve();
  }

  return new Promise((resolve, reject) => {
    const existingScript = document.getElementById(
      GOOGLE_CLIENT_SCRIPT_ID,
    ) as HTMLScriptElement | null;
    if (existingScript) {
      existingScript.addEventListener("load", () => resolve(), { once: true });
      existingScript.addEventListener(
        "error",
        () => reject(new Error("Failed to load Google script")),
        {
          once: true,
        },
      );
      return;
    }

    const script = document.createElement("script");
    script.id = GOOGLE_CLIENT_SCRIPT_ID;
    script.src = "https://accounts.google.com/gsi/client";
    script.async = true;
    script.defer = true;
    script.onload = () => resolve();
    script.onerror = () => reject(new Error("Failed to load Google script"));
    document.head.appendChild(script);
  });
}

export function GoogleOneTap(): null {
  const navigate = useNavigate();
  const { session, loading, signInWithGoogleIdToken } = useAuth();

  useEffect(() => {
    if (loading || session || !googleClientId) {
      return;
    }

    let cancelled = false;

    void (async () => {
      try {
        await ensureGoogleScript();
        if (cancelled || !window.google?.accounts?.id) {
          return;
        }

        const { rawNonce, hashedNonce } = await generateGoogleNonce();
        if (cancelled) {
          return;
        }

        window.google.accounts.id.initialize({
          client_id: googleClientId,
          nonce: hashedNonce,
          use_fedcm_for_prompt: true,
          auto_select: false,
          cancel_on_tap_outside: false,
          callback: async (response: GoogleCredentialResponse) => {
            if (!response.credential) {
              toast.error("Google sign-in did not return a credential.");
              return;
            }

            const { error } = await signInWithGoogleIdToken(response.credential, rawNonce);
            if (error) {
              toast.error("Google sign-in failed", { description: error.message });
              return;
            }

            const { track } = await import("@/lib/analytics");
            track("logged_in", { method: "google_one_tap" });
            navigate("/app", { replace: true });
          },
        });

        window.google.accounts.id.prompt();
      } catch (error) {
        logger.warn("Google One Tap initialization failed:", error);
      }
    })();

    return () => {
      cancelled = true;
      window.google?.accounts?.id.cancel();
    };
  }, [loading, navigate, session, signInWithGoogleIdToken]);

  return null;
}
