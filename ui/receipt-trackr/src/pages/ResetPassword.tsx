import { useEffect, useMemo, useState } from "react";
import { Link, useLocation, useNavigate } from "react-router-dom";
import { useMutation } from "@tanstack/react-query";
import { Mail, Lock, Loader2, ArrowLeft } from "lucide-react";

import { requestPasswordReset, confirmPasswordReset } from "@/lib/api";
import { useToast } from "@/hooks/use-toast";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { Card, CardContent, CardDescription, CardFooter, CardHeader, CardTitle } from "@/components/ui/card";

const parseParams = (search: string, hash: string) => {
  const searchParams = new URLSearchParams(search);
  const hashParams = new URLSearchParams(hash.startsWith("#") ? hash.slice(1) : hash);

  const type = hashParams.get("type") ?? searchParams.get("type");
  const accessToken =
    hashParams.get("access_token") ?? searchParams.get("access_token") ?? searchParams.get("token");

  return { type, accessToken };
};

const ResetPassword = () => {
  const location = useLocation();
  const navigate = useNavigate();
  const { toast } = useToast();

  const [{ mode, token }, setResetState] = useState(() => ({ mode: "request" as "request" | "confirm", token: "" }));
  const [email, setEmail] = useState("");
  const [requestSent, setRequestSent] = useState(false);
  const [password, setPassword] = useState("");
  const [confirmPassword, setConfirmPassword] = useState("");

  useEffect(() => {
    const { type, accessToken } = parseParams(location.search, location.hash);
    if (type === "recovery" && accessToken) {
      setResetState({ mode: "confirm", token: accessToken });
      // Remove sensitive tokens from the URL once captured.
      window.history.replaceState(null, "", `${location.pathname}`);
    } else {
      setResetState({ mode: "request", token: "" });
    }
  }, [location]);

  const tokenMissing = useMemo(() => mode === "confirm" && !token, [mode, token]);

  const requestMutation = useMutation({
    mutationFn: () => requestPasswordReset(email),
    onSuccess: () => {
      setRequestSent(true);
      toast({
        title: "Email sent",
        description: "If that address exists, you'll receive password reset instructions shortly.",
      });
    },
    onError: (error: unknown) => {
      const message = error instanceof Error ? error.message : "Could not send reset email";
      toast({ title: "Request failed", description: message, variant: "destructive" });
    },
  });

  const confirmMutation = useMutation({
    mutationFn: () => {
      if (!token) {
        throw new Error("Reset token missing");
      }
      return confirmPasswordReset(token, password);
    },
    onSuccess: () => {
      toast({ title: "Password updated", description: "You can now sign in with your new password." });
      navigate("/login", { replace: true });
    },
    onError: (error: unknown) => {
      const message = error instanceof Error ? error.message : "Unable to reset password";
      toast({ title: "Reset failed", description: message, variant: "destructive" });
    },
  });

  const handleRequestSubmit = (event: React.FormEvent) => {
    event.preventDefault();
    setRequestSent(false);
    requestMutation.mutate();
  };

  const handleConfirmSubmit = (event: React.FormEvent) => {
    event.preventDefault();
    if (password.length < 8) {
      toast({
        title: "Password too short",
        description: "Please choose a password with at least 8 characters.",
        variant: "destructive",
      });
      return;
    }
    if (password !== confirmPassword) {
      toast({ title: "Passwords do not match", description: "Re-enter your new password.", variant: "destructive" });
      return;
    }
    confirmMutation.mutate();
  };

  return (
    <div className="min-h-screen flex items-center justify-center bg-background p-4">
      <Card className="w-full max-w-md shadow-lg">
        <CardHeader className="space-y-1 text-center">
          <div className="flex justify-center mb-4">
            <div className="h-12 w-12 rounded-lg bg-primary flex items-center justify-center">
              {mode === "confirm" ? (
                <Lock className="h-6 w-6 text-primary-foreground" />
              ) : (
                <Mail className="h-6 w-6 text-primary-foreground" />
              )}
            </div>
          </div>
          <CardTitle className="text-2xl font-bold">
            {mode === "confirm" ? "Set a new password" : "Reset your password"}
          </CardTitle>
          <CardDescription>
            {mode === "confirm"
              ? "Enter a new password for your account."
              : "We'll email you instructions to reset your password."}
          </CardDescription>
        </CardHeader>
        {mode === "confirm" ? (
          <form onSubmit={handleConfirmSubmit}>
            <CardContent className="space-y-4">
              <div className="space-y-2">
                <Label htmlFor="new-password">New password</Label>
                <div className="relative">
                  <Lock className="absolute left-3 top-3 h-4 w-4 text-muted-foreground" />
                  <Input
                    id="new-password"
                    type="password"
                    placeholder="Enter a new password"
                    value={password}
                    onChange={(event) => setPassword(event.target.value)}
                    className="pl-10"
                    required
                    minLength={8}
                    disabled={confirmMutation.isLoading || tokenMissing}
                  />
                </div>
              </div>
              <div className="space-y-2">
                <Label htmlFor="confirm-password">Confirm password</Label>
                <div className="relative">
                  <Lock className="absolute left-3 top-3 h-4 w-4 text-muted-foreground" />
                  <Input
                    id="confirm-password"
                    type="password"
                    placeholder="Re-enter your new password"
                    value={confirmPassword}
                    onChange={(event) => setConfirmPassword(event.target.value)}
                    className="pl-10"
                    required
                    minLength={8}
                    disabled={confirmMutation.isLoading || tokenMissing}
                  />
                </div>
              </div>
              {tokenMissing && (
                <p className="text-sm text-destructive">Reset token missing or invalid. Request a new link.</p>
              )}
            </CardContent>
            <CardFooter className="flex flex-col space-y-4">
              <Button type="submit" className="w-full" disabled={confirmMutation.isLoading || tokenMissing}>
                {confirmMutation.isLoading ? (
                  <>
                    <Loader2 className="mr-2 h-4 w-4 animate-spin" />
                    Updating password...
                  </>
                ) : (
                  "Update password"
                )}
              </Button>
              <Button
                type="button"
                variant="ghost"
                className="w-full"
                onClick={() => navigate("/login")}
              >
                <ArrowLeft className="mr-2 h-4 w-4" /> Back to sign in
              </Button>
            </CardFooter>
          </form>
        ) : (
          <form onSubmit={handleRequestSubmit}>
            <CardContent className="space-y-4">
              <div className="space-y-2">
                <Label htmlFor="email">Email</Label>
                <div className="relative">
                  <Mail className="absolute left-3 top-3 h-4 w-4 text-muted-foreground" />
                  <Input
                    id="email"
                    type="email"
                    placeholder="name@example.com"
                    value={email}
                    onChange={(event) => setEmail(event.target.value)}
                    className="pl-10"
                    required
                    disabled={requestMutation.isLoading}
                  />
                </div>
              </div>
              {requestSent && (
                <p className="text-sm text-muted-foreground">
                  If an account exists for {email}, check your inbox for a reset link.
                </p>
              )}
            </CardContent>
            <CardFooter className="flex flex-col space-y-4">
              <Button type="submit" className="w-full" disabled={requestMutation.isLoading}>
                {requestMutation.isLoading ? (
                  <>
                    <Loader2 className="mr-2 h-4 w-4 animate-spin" />
                    Sending email...
                  </>
                ) : (
                  "Send reset link"
                )}
              </Button>
              <p className="text-sm text-center text-muted-foreground">
                Remembered your password? {" "}
                <Link to="/login" className="text-primary hover:underline font-medium">
                  Back to sign in
                </Link>
              </p>
            </CardFooter>
          </form>
        )}
      </Card>
    </div>
  );
};

export default ResetPassword;
