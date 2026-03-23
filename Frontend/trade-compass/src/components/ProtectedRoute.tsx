import { useEffect, useState, type ReactNode } from "react";
import { Navigate } from "react-router-dom";
import { Loader2 } from "lucide-react";
import { useAuth } from "@/contexts/AuthContext";
import { supabase } from "@/lib/supabase";

type ProtectedRouteProps = {
  children: ReactNode;
};

const loadingSpinner = (
  <div className="flex min-h-screen items-center justify-center bg-background">
    <Loader2 className="h-8 w-8 animate-spin text-primary" aria-hidden />
  </div>
);

export function ProtectedRoute({ children }: ProtectedRouteProps) {
  const { user, loading } = useAuth();
  const [authorized, setAuthorized] = useState(false);
  const [checkingAuth, setCheckingAuth] = useState(true);

  useEffect(() => {
    if (!user?.id) {
      setCheckingAuth(false);
      setAuthorized(false);
      return;
    }
    const email = user.email;
    if (!email) {
      setAuthorized(false);
      setCheckingAuth(false);
      return;
    }
    let cancelled = false;
    setCheckingAuth(true);
    (async () => {
      try {
        const { data, error } = await supabase
          .from("allowed_emails")
          .select("email")
          .eq("email", email)
          .maybeSingle();
        if (cancelled) return;
        setAuthorized(!error && data != null);
      } catch {
        if (cancelled) return;
        setAuthorized(false);
      } finally {
        if (!cancelled) setCheckingAuth(false);
      }
    })();
    return () => {
      cancelled = true;
    };
  }, [user?.id]);

  if (loading) {
    return loadingSpinner;
  }

  if (!user) {
    return <Navigate to="/login" replace />;
  }

  // Redirect unconfirmed users to the email verification page
  if (!user.email_confirmed_at) {
    return <Navigate to="/verify-email" replace state={{ email: user.email }} />;
  }

  if (checkingAuth) {
    return loadingSpinner;
  }

  if (!authorized) {
    return <Navigate to="/not-authorized" replace />;
  }

  return <>{children}</>;
}
