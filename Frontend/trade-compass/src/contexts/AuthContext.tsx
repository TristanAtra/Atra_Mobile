import { createContext, useCallback, useContext, useEffect, useState, type ReactNode } from "react";
import type { Session, User } from "@supabase/supabase-js";
import { supabase } from "@/lib/supabase";
import { identifyUser, resetUser } from "@/lib/analytics";

type AuthContextValue = {
  user: User | null;
  session: Session | null;
  loading: boolean;
  signUp: (email: string, password: string) => Promise<{ error: Error | null }>;
  signInWithGoogle: () => Promise<{ error: Error | null }>;
  signInWithGoogleIdToken: (token: string, nonce: string) => Promise<{ error: Error | null }>;
  signIn: (
    email: string,
    password: string,
  ) => Promise<{ error: Error | null; emailConfirmed?: boolean }>;
  signOut: () => Promise<void>;
  verifyOtp: (email: string, token: string) => Promise<{ error: Error | null }>;
  resendSignUpOtp: (email: string) => Promise<{ error: Error | null }>;
  requestPasswordReset: (email: string) => Promise<{ error: Error | null }>;
  verifyRecoveryOtp: (email: string, token: string) => Promise<{ error: Error | null }>;
  updatePassword: (newPassword: string) => Promise<{ error: Error | null }>;
};

const AuthContext = createContext<AuthContextValue | null>(null);

export function AuthProvider({ children }: { children: ReactNode }) {
  const [user, setUser] = useState<User | null>(null);
  const [session, setSession] = useState<Session | null>(null);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    supabase.auth.getSession().then(({ data: { session: s } }) => {
      setSession(s);
      setUser(s?.user ?? null);
      setLoading(false);
    });

    const {
      data: { subscription },
    } = supabase.auth.onAuthStateChange((_event, s) => {
      setSession(s);
      setUser(s?.user ?? null);
      setLoading(false);

      // Link analytics identity to the authenticated user
      if (s?.user) {
        identifyUser(s.user.id, s.user.email ?? undefined);
      }
    });

    return () => subscription.unsubscribe();
  }, []);

  const signUp = useCallback(
    async (email: string, password: string): Promise<{ error: Error | null }> => {
      const { error } = await supabase.auth.signUp({ email, password });
      return { error: error ? new Error(error.message) : null };
    },
    [],
  );

  const signIn = useCallback(
    async (
      email: string,
      password: string,
    ): Promise<{ error: Error | null; emailConfirmed?: boolean }> => {
      const { data, error } = await supabase.auth.signInWithPassword({ email, password });
      if (error) {
        return { error: new Error(error.message) };
      }
      const emailConfirmed = data.user?.email_confirmed_at != null;
      return { error: null, emailConfirmed };
    },
    [],
  );

  const signInWithGoogle = useCallback(async (): Promise<{ error: Error | null }> => {
    const redirectTo = `${window.location.origin}/app`;
    const { data, error } = await supabase.auth.signInWithOAuth({
      provider: "google",
      options: {
        redirectTo,
        skipBrowserRedirect: true,
      },
    });

    if (error) {
      return { error: new Error(error.message) };
    }

    if (!data.url) {
      return {
        error: new Error(
          "Google sign-in did not return a redirect URL. Verify the Google provider is enabled in Supabase.",
        ),
      };
    }

    window.location.assign(data.url);
    return { error: null };
  }, []);

  const signInWithGoogleIdToken = useCallback(
    async (token: string, nonce: string): Promise<{ error: Error | null }> => {
      const { error } = await supabase.auth.signInWithIdToken({
        provider: "google",
        token,
        nonce,
      });

      return { error: error ? new Error(error.message) : null };
    },
    [],
  );

  const verifyOtp = useCallback(
    async (email: string, token: string): Promise<{ error: Error | null }> => {
      const { error } = await supabase.auth.verifyOtp({
        email,
        token,
        type: "signup",
      });
      return { error: error ? new Error(error.message) : null };
    },
    [],
  );

  const resendSignUpOtp = useCallback(async (email: string): Promise<{ error: Error | null }> => {
    const { error } = await supabase.auth.resend({
      type: "signup",
      email,
    });
    return { error: error ? new Error(error.message) : null };
  }, []);

  const requestPasswordReset = useCallback(
    async (email: string): Promise<{ error: Error | null }> => {
      const { error } = await supabase.auth.resetPasswordForEmail(email);
      return { error: error ? new Error(error.message) : null };
    },
    [],
  );

  const verifyRecoveryOtp = useCallback(
    async (email: string, token: string): Promise<{ error: Error | null }> => {
      const { error } = await supabase.auth.verifyOtp({
        email,
        token,
        type: "recovery",
      });
      return { error: error ? new Error(error.message) : null };
    },
    [],
  );

  const updatePassword = useCallback(
    async (newPassword: string): Promise<{ error: Error | null }> => {
      const { error } = await supabase.auth.updateUser({ password: newPassword });
      return { error: error ? new Error(error.message) : null };
    },
    [],
  );

  const signOut = useCallback(async () => {
    resetUser();
    await supabase.auth.signOut();
  }, []);

  const value: AuthContextValue = {
    user,
    session,
    loading,
    signUp,
    signInWithGoogle,
    signInWithGoogleIdToken,
    signIn,
    signOut,
    verifyOtp,
    resendSignUpOtp,
    requestPasswordReset,
    verifyRecoveryOtp,
    updatePassword,
  };

  return <AuthContext.Provider value={value}>{children}</AuthContext.Provider>;
}

export function useAuth(): AuthContextValue {
  const ctx = useContext(AuthContext);
  if (ctx == null) {
    throw new Error("useAuth must be used within AuthProvider");
  }
  return ctx;
}
