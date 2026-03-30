import { useNavigate, Link } from "react-router-dom";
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
import { LogOut } from "lucide-react";

const NotAuthorized = () => {
  const navigate = useNavigate();
  const { signOut } = useAuth();

  const handleLogOut = async () => {
    await signOut();
    navigate("/", { replace: true });
  };

  return (
    <>
      <PageSEO
        path="/not-authorized"
        title="Access Restricted — Atra Terminal"
        description="Your account is on the waitlist."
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
                <Link to="/">Back to home</Link>
              </Button>
            </div>
          </div>
        </nav>

        <main className="flex flex-1 items-center justify-center p-4">
          <Card className="w-full max-w-md">
            <CardHeader>
              <CardTitle>You're on the waitlist</CardTitle>
              <CardDescription>
                Thank you for your interest. You're already on our waitlist. We will notify you as
                soon as our internal beta testing is complete and your access is ready.
              </CardDescription>
            </CardHeader>
            <CardContent>
              <p className="text-sm text-muted-foreground">
                If you have any questions in the meantime, please reach out to us at{" "}
                <a
                  href="mailto:info@atratechs.com"
                  className="text-primary underline underline-offset-4 hover:no-underline"
                >
                  info@atratechs.com
                </a>
                . You can log out below to return to the home page.
              </p>
            </CardContent>
            <CardFooter>
              <Button onClick={handleLogOut} variant="default" className="w-full gap-2">
                <LogOut className="h-4 w-4" />
                Log out
              </Button>
            </CardFooter>
          </Card>
        </main>
      </div>
    </>
  );
};

export default NotAuthorized;
