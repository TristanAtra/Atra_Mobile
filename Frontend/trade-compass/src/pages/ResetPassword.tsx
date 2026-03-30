import { useState, useEffect, useCallback } from "react";
import { useNavigate, useLocation, Link } from "react-router-dom";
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
import {
  InputOTP,
  InputOTPGroup,
  InputOTPSlot,
  InputOTPSeparator,
} from "@/components/ui/input-otp";
import { REGEXP_ONLY_DIGITS } from "input-otp";

const RESEND_COOLDOWN_SECONDS = 60;

const newPasswordSchema = z
  .object({
    password: z.string().min(6, "Password must be at least 6 characters."),
    confirmPassword: z.string(),
  })
  .refine((data) => data.password === data.confirmPassword, {
    message: "Passwords do not match.",
    path: ["confirmPassword"],
  });

type NewPasswordFormValues = z.infer<typeof newPasswordSchema>;

const ResetPassword = () => {
  const navigate = useNavigate();
  const location = useLocation();
  const { verifyRecoveryOtp, updatePassword, requestPasswordReset } = useAuth();

  const email = (location.state as { email?: string } | null)?.email ?? "";

  // Phase: "code" = enter OTP, "password" = enter new password
  const [phase, setPhase] = useState<"code" | "password">("code");
  const [otp, setOtp] = useState("");
  const [submitError, setSubmitError] = useState<string | null>(null);
  const [isSubmitting, setIsSubmitting] = useState(false);
  const [resendCooldown, setResendCooldown] = useState(0);
  const [resendSuccess, setResendSuccess] = useState(false);

  const form = useForm<NewPasswordFormValues>({
    resolver: zodResolver(newPasswordSchema),
    defaultValues: {
      password: "",
      confirmPassword: "",
    },
  });

  // Redirect if no email in state
  useEffect(() => {
    if (!email) {
      navigate("/forgot-password", { replace: true });
    }
  }, [email, navigate]);

  // Resend cooldown timer
  useEffect(() => {
    if (resendCooldown <= 0) return;
    const timer = setInterval(() => {
      setResendCooldown((prev) => prev - 1);
    }, 1000);
    return () => clearInterval(timer);
  }, [resendCooldown]);

  // Verify the OTP code
  const handleVerifyCode = useCallback(async () => {
    if (otp.length !== 8) return;

    setSubmitError(null);
    setIsSubmitting(true);

    const { error } = await verifyRecoveryOtp(email, otp);

    if (error) {
      setIsSubmitting(false);
      if (error.message.toLowerCase().includes("expired")) {
        setSubmitError("Code expired. Please request a new one.");
      } else {
        setSubmitError(error.message || "Invalid code. Please try again.");
      }
      setOtp("");
      return;
    }

    setIsSubmitting(false);
    setSubmitError(null);
    setPhase("password");
  }, [otp, email, verifyRecoveryOtp]);

  // Set the new password
  const handleSetPassword = async (values: NewPasswordFormValues) => {
    setSubmitError(null);

    const { error } = await updatePassword(values.password);

    if (error) {
      setSubmitError(error.message || "Failed to update password.");
      return;
    }

    const { track } = await import("@/lib/analytics");
    track("password_reset");
    navigate("/app", { replace: true });
  };

  // Resend the recovery code
  const handleResend = useCallback(async () => {
    if (resendCooldown > 0) return;

    setSubmitError(null);
    setResendSuccess(false);

    const { error } = await requestPasswordReset(email);

    if (error) {
      setSubmitError(error.message || "Failed to resend code. Please try again.");
      return;
    }

    setResendSuccess(true);
    setResendCooldown(RESEND_COOLDOWN_SECONDS);
  }, [email, resendCooldown, requestPasswordReset]);

  if (!email) return null;

  return (
    <>
      <PageSEO
        path="/reset-password"
        title="Set New Password — Atra Terminal"
        description="Set a new password for your Atra account."
        noIndex={true}
      />
      <div className="flex min-h-screen flex-col bg-background">
        <nav className="border-b border-border/60 bg-card/50 backdrop-blur-sm">
          <div className="mx-auto max-w-7xl px-4 sm:px-6 lg:px-8">
            <div className="flex h-16 items-center justify-between">
              <Link to="/">
                <AtraLogo />
              </Link>
            </div>
          </div>
        </nav>

        <main className="flex flex-1 items-center justify-center p-4">
          <Card className="w-full max-w-md">
            {phase === "code" ? (
              <>
                <CardHeader className="text-center">
                  <CardTitle>Enter reset code</CardTitle>
                  <CardDescription>
                    We sent an 8-digit code to{" "}
                    <span className="font-medium text-foreground">{email}</span>
                  </CardDescription>
                </CardHeader>

                <CardContent className="space-y-6">
                  {submitError && (
                    <p className="text-center text-sm font-medium text-destructive" role="alert">
                      {submitError}
                    </p>
                  )}

                  {resendSuccess && !submitError && (
                    <p className="text-center text-sm font-medium text-green-600 dark:text-green-400">
                      A new code has been sent to your email.
                    </p>
                  )}

                  <div className="flex justify-center">
                    <InputOTP
                      maxLength={8}
                      pattern={REGEXP_ONLY_DIGITS}
                      value={otp}
                      onChange={setOtp}
                      disabled={isSubmitting}
                    >
                      <InputOTPGroup>
                        <InputOTPSlot index={0} />
                        <InputOTPSlot index={1} />
                        <InputOTPSlot index={2} />
                        <InputOTPSlot index={3} />
                      </InputOTPGroup>
                      <InputOTPSeparator />
                      <InputOTPGroup>
                        <InputOTPSlot index={4} />
                        <InputOTPSlot index={5} />
                        <InputOTPSlot index={6} />
                        <InputOTPSlot index={7} />
                      </InputOTPGroup>
                    </InputOTP>
                  </div>

                  <p className="text-center text-xs text-muted-foreground">
                    The code expires in 10 minutes.
                  </p>
                </CardContent>

                <CardFooter className="flex flex-col gap-4">
                  <Button
                    className="w-full"
                    onClick={handleVerifyCode}
                    disabled={otp.length !== 8 || isSubmitting}
                  >
                    {isSubmitting ? "Verifying…" : "Verify code"}
                  </Button>

                  <p className="text-center text-sm text-muted-foreground">
                    Didn&apos;t receive the code?{" "}
                    {resendCooldown > 0 ? (
                      <span className="text-muted-foreground">Resend in {resendCooldown}s</span>
                    ) : (
                      <button
                        type="button"
                        onClick={handleResend}
                        className="font-medium text-primary underline-offset-4 hover:underline"
                      >
                        Resend code
                      </button>
                    )}
                  </p>

                  <p className="text-center text-sm text-muted-foreground">
                    <Link
                      to="/login"
                      className="font-medium text-primary underline-offset-4 hover:underline"
                    >
                      Back to login
                    </Link>
                  </p>
                </CardFooter>
              </>
            ) : (
              <>
                <CardHeader>
                  <CardTitle>Set new password</CardTitle>
                  <CardDescription>Choose a new password for your account.</CardDescription>
                </CardHeader>
                <Form {...form}>
                  <form onSubmit={form.handleSubmit(handleSetPassword)} className="space-y-4">
                    <CardContent className="space-y-4 pt-0">
                      {submitError && (
                        <p className="text-sm font-medium text-destructive" role="alert">
                          {submitError}
                        </p>
                      )}
                      <FormField
                        control={form.control}
                        name="password"
                        render={({ field }) => (
                          <FormItem>
                            <FormLabel>New password</FormLabel>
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
                            <FormLabel>Confirm new password</FormLabel>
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
                        disabled={form.formState.isSubmitting}
                      >
                        {form.formState.isSubmitting ? "Updating password…" : "Reset password"}
                      </Button>
                    </CardFooter>
                  </form>
                </Form>
              </>
            )}
          </Card>
        </main>
      </div>
    </>
  );
};

export default ResetPassword;
