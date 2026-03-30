import { useState } from "react";
import { useNavigate, Link } from "react-router-dom";
import { useForm } from "react-hook-form";
import { zodResolver } from "@hookform/resolvers/zod";
import { z } from "zod";
import { useAuth } from "@/contexts/AuthContext";
import { AtraLogo } from "@/components/AtraLogo";
import { PageSEO } from "@/components/PageSEO";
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

const forgotPasswordSchema = z.object({
  email: z.string().email("Please enter a valid email address."),
});

type ForgotPasswordFormValues = z.infer<typeof forgotPasswordSchema>;

const ForgotPassword = () => {
  const navigate = useNavigate();
  const { requestPasswordReset } = useAuth();
  const [submitError, setSubmitError] = useState<string | null>(null);

  const form = useForm<ForgotPasswordFormValues>({
    resolver: zodResolver(forgotPasswordSchema),
    defaultValues: {
      email: "",
    },
  });

  const onSubmit = async (values: ForgotPasswordFormValues) => {
    setSubmitError(null);
    const { error } = await requestPasswordReset(values.email);
    if (error) {
      setSubmitError(error.message);
      return;
    }
    navigate("/reset-password", {
      replace: true,
      state: { email: values.email },
    });
  };

  return (
    <>
      <PageSEO
        path="/forgot-password"
        title="Reset Password — Atra Terminal"
        description="Reset your Atra account password."
        noIndex={true}
      />
      <div className="flex min-h-screen flex-col bg-background">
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
              <CardTitle>Forgot password</CardTitle>
              <CardDescription>
                Enter your email and we&apos;ll send you a code to reset your password.
              </CardDescription>
            </CardHeader>
            <Form {...form}>
              <form onSubmit={form.handleSubmit(onSubmit)} className="space-y-4">
                <CardContent className="space-y-4 pt-0">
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
                </CardContent>
                <CardFooter className="flex flex-col gap-4">
                  <Button type="submit" className="w-full" disabled={form.formState.isSubmitting}>
                    {form.formState.isSubmitting ? "Sending code…" : "Send reset code"}
                  </Button>
                  <p className="text-center text-sm text-muted-foreground">
                    Remember your password?{" "}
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

export default ForgotPassword;
