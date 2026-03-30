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

const signUpSchema = z
  .object({
    email: z.string().email("Please enter a valid email address."),
    password: z.string().min(6, "Password must be at least 6 characters."),
    confirmPassword: z.string(),
  })
  .refine((data) => data.password === data.confirmPassword, {
    message: "Passwords do not match.",
    path: ["confirmPassword"],
  });

type SignUpFormValues = z.infer<typeof signUpSchema>;

const SignUp = () => {
  const navigate = useNavigate();
  const { signUp, signInWithGoogle } = useAuth();
  const [submitError, setSubmitError] = useState<string | null>(null);
  const [isGoogleSubmitting, setIsGoogleSubmitting] = useState(false);

  const form = useForm<SignUpFormValues>({
    resolver: zodResolver(signUpSchema),
    defaultValues: {
      email: "",
      password: "",
      confirmPassword: "",
    },
  });

  const onSubmit = async (values: SignUpFormValues) => {
    setSubmitError(null);
    const { error } = await signUp(values.email, values.password);
    if (error) {
      setSubmitError(error.message);
      return;
    }
    const { track } = await import("@/lib/analytics");
    track("signed_up");
    navigate("/verify-email", { replace: true, state: { email: values.email } });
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
        path="/signup"
        title="Sign Up — Atra Terminal"
        description="Create your Atra account and start analyzing markets with professional indicators and backtesting."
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
                <Link to="/login">Log in</Link>
              </Button>
            </div>
          </div>
        </nav>

        <main className="flex flex-1 items-center justify-center p-4">
          <Card className="w-full max-w-md">
            <CardHeader>
              <CardTitle>Create an account</CardTitle>
              <CardDescription>
                Create your account with Google or with email and password.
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
                            autoComplete="new-password"
                            {...field}
                          />
                        </FormControl>
                        <FormMessage />
                      </FormItem>
                    )}
                  />
                  <FormField
                    control={form.control}
                    name="confirmPassword"
                    render={({ field }) => (
                      <FormItem>
                        <FormLabel>Confirm password</FormLabel>
                        <FormControl>
                          <Input
                            type="password"
                            placeholder="••••••••"
                            autoComplete="new-password"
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
                    {form.formState.isSubmitting ? "Signing up…" : "Sign up"}
                  </Button>
                  <p className="text-center text-sm text-muted-foreground">
                    Already have an account?{" "}
                    <Link
                      to="/login"
                      className="font-medium text-primary underline-offset-4 hover:underline"
                    >
                      Log in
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

export default SignUp;
