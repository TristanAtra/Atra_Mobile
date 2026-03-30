import { useState, useEffect, useCallback } from "react";
import { useNavigate, useLocation, Link } from "react-router-dom";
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
  InputOTP,
  InputOTPGroup,
  InputOTPSlot,
  InputOTPSeparator,
} from "@/components/ui/input-otp";
import { REGEXP_ONLY_DIGITS } from "input-otp";

const RESEND_COOLDOWN_SECONDS = 60;

const VerifyEmail = () => {
  const navigate = useNavigate();
  const location = useLocation();
  const { verifyOtp, resendSignUpOtp } = useAuth();

  const email = (location.state as { email?: string } | null)?.email ?? "";

  const [otp, setOtp] = useState("");
  const [submitError, setSubmitError] = useState<string | null>(null);
  const [isVerifying, setIsVerifying] = useState(false);
  const [resendCooldown, setResendCooldown] = useState(0);
  const [resendSuccess, setResendSuccess] = useState(false);

  // Redirect to signup if no email was passed via route state
  useEffect(() => {
    if (!email) {
      navigate("/signup", { replace: true });
    }
  }, [email, navigate]);

  // Countdown timer for resend cooldown
  useEffect(() => {
    if (resendCooldown <= 0) return;
    const timer = setInterval(() => {
      setResendCooldown((prev) => prev - 1);
    }, 1000);
    return () => clearInterval(timer);
  }, [resendCooldown]);

  const handleVerify = useCallback(async () => {
    if (otp.length !== 8) return;

    setSubmitError(null);
    setIsVerifying(true);

    const { error } = await verifyOtp(email, otp);

    if (error) {
      setIsVerifying(false);
      if (error.message.toLowerCase().includes("expired")) {
        setSubmitError("Code expired. Please request a new one.");
      } else {
        setSubmitError(error.message || "Invalid code. Please try again.");
      }
      setOtp("");
      return;
    }

    const { track } = await import("@/lib/analytics");
    track("email_verified");
    navigate("/app", { replace: true });
  }, [otp, email, verifyOtp, navigate]);

  const handleResend = useCallback(async () => {
    if (resendCooldown > 0) return;

    setSubmitError(null);
    setResendSuccess(false);

    const { error } = await resendSignUpOtp(email);

    if (error) {
      setSubmitError(error.message || "Failed to resend code. Please try again.");
      return;
    }

    setResendSuccess(true);
    setResendCooldown(RESEND_COOLDOWN_SECONDS);
  }, [email, resendCooldown, resendSignUpOtp]);

  if (!email) return null;

  return (
    <>
      <PageSEO
        path="/verify-email"
        title="Verify Email — Atra Terminal"
        description="Verify your email address to activate your Atra account."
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
            <CardHeader className="text-center">
              <CardTitle>Check your email</CardTitle>
              <CardDescription>
                We sent an 8-digit verification code to{" "}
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
                  disabled={isVerifying}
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
                onClick={handleVerify}
                disabled={otp.length !== 8 || isVerifying}
              >
                {isVerifying ? "Verifying…" : "Verify email"}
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
                Wrong email?{" "}
                <Link
                  to="/signup"
                  className="font-medium text-primary underline-offset-4 hover:underline"
                >
                  Sign up again
                </Link>
              </p>
            </CardFooter>
          </Card>
        </main>
      </div>
    </>
  );
};

export default VerifyEmail;
