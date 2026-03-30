import { useState } from "react";
import { useNavigate, Link } from "react-router-dom";
import { useForm } from "react-hook-form";
import { zodResolver } from "@hookform/resolvers/zod";
import { z } from "zod";
import { GoogleOneTap } from "@/components/auth/GoogleOneTap";
import { AtraLogo } from "@/components/AtraLogo";
import { PageSEO } from "@/components/PageSEO";
import { useAuth } from "@/contexts/AuthContext";
import { Button } from "@/components/ui/button";
import {
  Card,
  CardContent,
  CardDescription,
  CardFooter,
  CardHeader,
  CardTitle,
} from "@/components/ui/card";
import {
  Form,
  FormControl,
  FormField,
  FormItem,
  FormLabel,
  FormMessage,
} from "@/components/ui/form";
import { Input } from "@/components/ui/input";
import { Separator } from "@/components/ui/separator";

const loginSchema = z.object({
  email: z.string().email("Please enter a valid email address."),
  password: z.string().min(1, "Password is required."),
});

type LoginFormValues = z.infer<typeof loginSchema>;

const Login = () => {
  const navigate = useNavigate();
  const { signIn, signInWithGoogle } = useAuth();
  const [submitError, setSubmitError] = useState<string | null>(null);
  const [isGoogleSubmitting, setIsGoogleSubmitting] = useState(false);

  const form = useForm<LoginFormValues>({
    resolver: zodResolver(loginSchema),
    defaultValues: {
      email: "",
      password: "",
    },
  });

  const onSubmit = async (values: LoginFormValues) => {
    setSubmitError(null);
    const { error, emailConfirmed } = await signIn(values.email, values.password);

    if (error) {
      // Supabase may return various messages for unconfirmed users
      const msg = error.message.toLowerCase();
      if (msg.includes("email not confirmed") || msg.includes("not confirmed")) {
        navigate("/verify-email", {
          replace: true,
          state: { email: values.email },
        });
        return;
      }
      setSubmitError(error.message);
      return;
    }

    // Login succeeded but email is not yet confirmed
    if (emailConfirmed === false) {
      navigate("/verify-email", {
        replace: true,
        state: { email: values.email },
      });
      return;
    }

    const { track } = await import("@/lib/analytics");
    track("logged_in");
    navigate("/app", { replace: true });
  };

  const onGoogleSignIn = async () => {
    setSubmitError(null);
    setIsGoogleSubmitting(true);
    const { error } = await signInWithGoogle();

    if (error) {
      setSubmitError(error.message);
      setIsGoogleSubmitting(false);
    }
  };

  return (
    <>
      <PageSEO
        path="/login"
        title="Log In — Atra Terminal"
        description="Sign in to Atra Terminal to access market analysis, indicators, and backtesting tools."
        noIndex={true}
      />
      <div className="flex min-h-screen flex-col bg-background">
        <GoogleOneTap />
        <nav className="border-b border-border/60 bg-card/50 backdrop-blur-sm">
          <div className="mx-auto max-w-7xl px-4 sm:px-6 lg:px-8">
            <div className="flex h-16 items-center justify-between">
              <Link to="/">
                <AtraLogo />
              </Link>
              <Button variant="ghost" asChild>
                <Link to="/signup">Sign up</Link>
              </Button>
            </div>
          </div>
        </nav>

        <main className="flex flex-1 items-center justify-center p-4">
          <Card className="w-full max-w-md">
            <CardHeader>
              <CardTitle>Log in</CardTitle>
              <CardDescription>
                Continue with Google or enter your email and password.
              </CardDescription>
            </CardHeader>
            <Form {...form}>
              <form onSubmit={form.handleSubmit(onSubmit)} className="space-y-4">
                <CardContent className="space-y-4 pt-0">
                  <Button
                    type="button"
                    variant="outline"
                    className="w-full"
                    onClick={onGoogleSignIn}
                    disabled={form.formState.isSubmitting || isGoogleSubmitting}
                  >
                    {isGoogleSubmitting ? "Redirecting to Google…" : "Continue with Google"}
                  </Button>
                  <div className="flex items-center gap-3">
                    <Separator className="flex-1" />
                    <span className="text-xs uppercase tracking-wide text-muted-foreground">
                      or
                    </span>
                    <Separator className="flex-1" />
                  </div>
                  {submitError && (
                    <p className="text-sm font-medium text-destructive" role="alert">
                      {submitError}
                    </p>
                  )}
                  <FormField
                    control={form.control}
                    name="email"
                    render={({ field }) => (
                      <FormItem>
                        <FormLabel>Email</FormLabel>
                        <FormControl>
                          <Input
                            type="email"
                            placeholder="you@example.com"
                            autoComplete="email"
                            {...field}
                          />
                        </FormControl>
                        <FormMessage />
                      </FormItem>
                    )}
                  />
                  <FormField
                    control={form.control}
                    name="password"
                    render={({ field }) => (
                      <FormItem>
                        <FormLabel>Password</FormLabel>
                        <FormControl>
                          <Input
                            type="password"
                            placeholder="••••••••"
                            autoComplete="current-password"
                            {...field}
                          />
                        </FormControl>
                        <FormMessage />
                      </FormItem>
                    )}
                  />
                </CardContent>
                <CardFooter className="flex flex-col gap-4">
                  <Button
                    type="submit"
                    className="w-full"
                    disabled={form.formState.isSubmitting || isGoogleSubmitting}
                  >
                    {form.formState.isSubmitting ? "Signing in…" : "Log in"}
                  </Button>
                  <Link
                    to="/forgot-password"
                    className="text-center text-sm font-medium text-primary underline-offset-4 hover:underline"
                  >
                    Forgot password?
                  </Link>
                  <p className="text-center text-sm text-muted-foreground">
                    Don&apos;t have an account?{" "}
                    <Link
                      to="/signup"
                      className="font-medium text-primary underline-offset-4 hover:underline"
                    >
                      Sign up
                    </Link>
                  </p>
                </CardFooter>
              </form>
            </Form>
          </Card>
        </main>
      </div>
    </>
  );
};

export default Login;
