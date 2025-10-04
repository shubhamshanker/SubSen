import { useEffect, useState } from "react";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { Separator } from "@/components/ui/separator";
import { ArrowLeft, Mail, Link2, CheckCircle2 } from "lucide-react";
import { useNavigate } from "react-router-dom";
import { useToast } from "@/hooks/use-toast";
import { useMutation, useQuery } from "@tanstack/react-query";
import {
  changePassword,
  disconnectGmail,
  fetchGmailAuthorizeUrl,
  fetchProfile,
  updateProfile,
} from "@/lib/api";

const Settings = () => {
  const [name, setName] = useState("");
  const [email, setEmail] = useState("");
  const [currentPassword, setCurrentPassword] = useState("");
  const [newPassword, setNewPassword] = useState("");
  const [confirmPassword, setConfirmPassword] = useState("");
  const [isGmailConnected, setIsGmailConnected] = useState<boolean>(false);
  const navigate = useNavigate();
  const { toast } = useToast();

  const profileQuery = useQuery({
    queryKey: ["profile"],
    queryFn: fetchProfile,
  });

  useEffect(() => {
    if (profileQuery.data) {
      setName(profileQuery.data.full_name ?? "");
      setEmail(profileQuery.data.email);
      setIsGmailConnected(Boolean(profileQuery.data.gmail_history_id));
    }
  }, [profileQuery.data]);

  const profileMutation = useMutation({
    mutationFn: () => updateProfile({ full_name: name }),
    onSuccess: () => {
      toast({
        title: "Profile updated",
        description: "Your profile information has been saved.",
      });
    },
    onError: (error: unknown) => {
      const message = error instanceof Error ? error.message : "Unable to update profile";
      toast({ title: "Update failed", description: message, variant: "destructive" });
    },
  });

  const passwordMutation = useMutation({
    mutationFn: () => changePassword(currentPassword, newPassword),
    onSuccess: () => {
      toast({
        title: "Password changed",
        description: "Your password has been updated successfully.",
      });
      setCurrentPassword("");
      setNewPassword("");
      setConfirmPassword("");
    },
    onError: (error: unknown) => {
      const message = error instanceof Error ? error.message : "Unable to change password";
      toast({ title: "Error", description: message, variant: "destructive" });
    },
  });

  const gmailAuthorizeMutation = useMutation({
    mutationFn: fetchGmailAuthorizeUrl,
    onSuccess: (data) => {
      toast({ title: "Redirecting to Google", description: "Complete the authorization flow." });
      window.location.href = data.authorization_url;
    },
    onError: (error: unknown) => {
      const message = error instanceof Error ? error.message : "Unable to start Gmail authorization";
      toast({ title: "Authorization failed", description: message, variant: "destructive" });
    },
  });

  const gmailDisconnectMutation = useMutation({
    mutationFn: disconnectGmail,
    onSuccess: () => {
      toast({
        title: "Gmail disconnected",
        description: "Your Gmail account has been disconnected.",
      });
      setIsGmailConnected(false);
    },
    onError: (error: unknown) => {
      const message = error instanceof Error ? error.message : "Unable to disconnect Gmail";
      toast({ title: "Error", description: message, variant: "destructive" });
    },
  });

  const handleProfileUpdate = (e: React.FormEvent) => {
    e.preventDefault();
    profileMutation.mutate();
  };

  const handlePasswordChange = (e: React.FormEvent) => {
    e.preventDefault();
    if (newPassword !== confirmPassword) {
      toast({
        title: "Error",
        description: "Passwords do not match.",
        variant: "destructive",
      });
      return;
    }
    passwordMutation.mutate();
  };

  const handleGmailConnect = () => {
    gmailAuthorizeMutation.mutate();
  };

  const handleGmailDisconnect = () => {
    gmailDisconnectMutation.mutate();
  };


  return (
    <div className="min-h-screen bg-background">
      <header className="border-b bg-card">
        <div className="container mx-auto px-4 py-4">
          <Button variant="ghost" onClick={() => navigate("/dashboard")} className="mb-2">
            <ArrowLeft className="h-4 w-4 mr-2" />
            Back to Dashboard
          </Button>
          <h1 className="text-3xl font-bold">Settings</h1>
        </div>
      </header>

      <main className="container mx-auto px-4 py-8 max-w-3xl">
        {/* Profile Information */}
        <Card className="mb-6 shadow-card">
          <CardHeader>
            <CardTitle>Profile Information</CardTitle>
            <CardDescription>Update your account details here</CardDescription>
          </CardHeader>
          <CardContent>
            <form onSubmit={handleProfileUpdate} className="space-y-4">
              <div className="space-y-2">
                <Label htmlFor="name">Name</Label>
                <Input
                  id="name"
                  value={name}
                  onChange={(e) => setName(e.target.value)}
                  disabled={profileMutation.isLoading}
                />
              </div>
              <div className="space-y-2">
                <Label htmlFor="email">Email</Label>
                <Input
                  id="email"
                  type="email"
                  value={email}
                  disabled
                />
              </div>
              <Button type="submit" disabled={profileMutation.isLoading}>
                {profileMutation.isLoading ? "Saving..." : "Save Changes"}
              </Button>
            </form>
          </CardContent>
        </Card>

        {/* Change Password */}
        <Card className="mb-6 shadow-card">
          <CardHeader>
            <CardTitle>Change Password</CardTitle>
            <CardDescription>Ensure your account stays secure</CardDescription>
          </CardHeader>
          <CardContent>
            <form onSubmit={handlePasswordChange} className="space-y-4">
              <div className="space-y-2">
                <Label htmlFor="current-password">Current Password</Label>
                <Input
                  id="current-password"
                  type="password"
                  value={currentPassword}
                  onChange={(e) => setCurrentPassword(e.target.value)}
                  disabled={passwordMutation.isLoading}
                />
              </div>
              <div className="space-y-2">
                <Label htmlFor="new-password">New Password</Label>
                <Input
                  id="new-password"
                  type="password"
                  value={newPassword}
                  onChange={(e) => setNewPassword(e.target.value)}
                  disabled={passwordMutation.isLoading}
                />
              </div>
              <div className="space-y-2">
                <Label htmlFor="confirm-password">Confirm New Password</Label>
                <Input
                  id="confirm-password"
                  type="password"
                  value={confirmPassword}
                  onChange={(e) => setConfirmPassword(e.target.value)}
                  disabled={passwordMutation.isLoading}
                />
              </div>
              <Button type="submit" disabled={passwordMutation.isLoading}>
                {passwordMutation.isLoading ? "Updating..." : "Update Password"}
              </Button>
            </form>
          </CardContent>
        </Card>

        {/* Gmail Connection */}
        <Card className="shadow-card">
          <CardHeader>
            <CardTitle>Gmail Connection</CardTitle>
            <CardDescription>
              Connect your Gmail to automatically track subscription emails
            </CardDescription>
          </CardHeader>
          <CardContent>
            {isGmailConnected ? (
              <div className="space-y-4">
                <div className="flex items-center space-x-2 text-success">
                  <CheckCircle2 className="h-5 w-5" />
                  <span className="font-medium">Connected as {profileQuery.data?.email ?? email}</span>
                </div>
                <Separator />
                <div className="flex gap-2">
                  <Button variant="outline" onClick={handleGmailConnect} disabled={gmailAuthorizeMutation.isLoading}>
                    <Link2 className="h-4 w-4 mr-2" />
                    Re-authorize
                  </Button>
                  <Button
                    variant="destructive"
                    onClick={handleGmailDisconnect}
                    disabled={gmailDisconnectMutation.isLoading}
                  >
                    Disconnect
                  </Button>
                </div>
              </div>
            ) : (
              <div className="space-y-4">
                <p className="text-sm text-muted-foreground">
                  Your Gmail is not currently connected. Connect it to start tracking your
                  subscriptions automatically.
                </p>
                <Button onClick={handleGmailConnect} disabled={gmailAuthorizeMutation.isLoading}>
                  <Mail className="h-4 w-4 mr-2" />
                  Connect Gmail
                </Button>
              </div>
            )}
          </CardContent>
        </Card>
      </main>
    </div>
  );
};

export default Settings;
