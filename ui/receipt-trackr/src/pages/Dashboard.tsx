import { useEffect, useMemo, useState } from "react";
import { Button } from "@/components/ui/button";
import { Badge } from "@/components/ui/badge";
import { Card } from "@/components/ui/card";
import { Select, SelectContent, SelectItem, SelectTrigger, SelectValue } from "@/components/ui/select";
import { Table, TableBody, TableCell, TableHead, TableHeader, TableRow } from "@/components/ui/table";
import { Input } from "@/components/ui/input";
import { RefreshCw, MoreVertical, TrendingUp, DollarSign, Calendar, Award, LogOut, Settings as SettingsIcon } from "lucide-react";
import { DropdownMenu, DropdownMenuContent, DropdownMenuItem, DropdownMenuSeparator, DropdownMenuTrigger } from "@/components/ui/dropdown-menu";
import { useNavigate } from "react-router-dom";
import { useToast } from "@/hooks/use-toast";
import AnalyticsCard from "@/components/AnalyticsCard";
import SubscriptionModal from "@/components/SubscriptionModal";
import { useMutation, useQuery } from "@tanstack/react-query";
import {
  fetchAnalytics,
  fetchSubscriptions,
  triggerSync,
  SyncRequestPayload,
  fetchGmailAuthorizeUrl,
  disconnectGmail,
  fetchProfile,
} from "@/lib/api";
import { getStoredUser, updateStoredUser, clearAuth, StoredUser } from "@/lib/auth";

interface Subscription {
  id: string;
  vendor: string;
  amount: string;
  type: string;
  interval: string;
  nextBillDate: string;
  logo?: string;
}

const Dashboard = () => {
  const [year, setYear] = useState("all");
  const [month, setMonth] = useState("all");
  const [subscriptionType, setSubscriptionType] = useState("All");
  const [selectedSubscription, setSelectedSubscription] = useState<Subscription | null>(null);
  const [isModalOpen, setIsModalOpen] = useState(false);
  const [monthsBack, setMonthsBack] = useState<number>(3);
  const [maxEmails, setMaxEmails] = useState<number>(50);
  const navigate = useNavigate();
  const { toast } = useToast();

  const [currentUser, setCurrentUser] = useState<StoredUser | null>(() => getStoredUser());
  const userInitials = useMemo(() => {
    if (!currentUser) return "--";
    const source = currentUser.full_name || currentUser.email;
    return source
      .split(" ")
      .filter(Boolean)
      .map((part) => part[0]?.toUpperCase() ?? "")
      .slice(0, 2)
      .join("") || "--";
  }, [currentUser]);

  const { data: analytics } = useQuery({
    queryKey: ["dashboard", "analytics"],
    queryFn: fetchAnalytics,
  });

  const { data: subscriptionsData } = useQuery({
    queryKey: ["dashboard", "subscriptions"],
    queryFn: fetchSubscriptions,
  });

  useQuery({
    queryKey: ["dashboard", "profile"],
    queryFn: fetchProfile,
    onSuccess: (profile) => {
      setCurrentUser(profile);
    },
  });

  const [subscriptions, setSubscriptions] = useState<Subscription[]>([]);

  useEffect(() => {
    if (subscriptionsData) {
      setSubscriptions(
        subscriptionsData.map((item) => ({
          id: item.id,
          vendor: item.vendor,
          amount: new Intl.NumberFormat("en-US", {
            style: "currency",
            currency: item.amount.currency,
          }).format(item.amount.amount),
          type: item.subscription_type,
          interval: item.billing_interval,
          nextBillDate: item.next_bill_date,
          logo: item.logo_url ?? undefined,
        })),
      );
    }
  }, [subscriptionsData]);

  useEffect(() => {
    const handleFocus = () => setCurrentUser(getStoredUser());
    window.addEventListener("focus", handleFocus);
    return () => window.removeEventListener("focus", handleFocus);
  }, []);

  useEffect(() => {
    const params = new URLSearchParams(window.location.search);
    if (params.get("gmail") === "connected") {
      toast({
        title: "Gmail connected",
        description: "Your Gmail account has been successfully connected.",
      });
      window.history.replaceState({}, "", window.location.pathname);
    }
  }, [toast]);

  const connectMutation = useMutation({
    mutationFn: fetchGmailAuthorizeUrl,
    onSuccess: ({ authorization_url }) => {
      window.location.href = authorization_url;
    },
    onError: (error: unknown) => {
      const message = error instanceof Error ? error.message : "Unable to connect Gmail";
      toast({ title: "Connection failed", description: message, variant: "destructive" });
    },
  });

  const disconnectMutation = useMutation({
    mutationFn: disconnectGmail,
    onSuccess: () => {
      toast({ title: "Gmail disconnected", description: "Reconnect to resume syncing." });
      updateStoredUser({ gmail_history_id: null });
      setCurrentUser((prev) => (prev ? { ...prev, gmail_history_id: null } : prev));
    },
    onError: (error: unknown) => {
      const message = error instanceof Error ? error.message : "Unable to disconnect Gmail";
      toast({ title: "Disconnect failed", description: message, variant: "destructive" });
    },
  });

  const { mutate: runSync, isPending: isSyncing } = useMutation({
    mutationFn: (input: SyncRequestPayload) => triggerSync(input),
    onSuccess: (result) => {
      const windowDetails = (() => {
        if (result.start_date || result.end_date) {
          const start = result.start_date ? new Date(result.start_date).toLocaleDateString() : "beginning";
          const end = result.end_date ? new Date(result.end_date).toLocaleDateString() : new Date().toLocaleDateString();
          return ` (${start} – ${end})`;
        }
        return "";
      })();

      const details = (() => {
        if (result.synced_count === 0) {
          return `No new emails found${windowDetails}.`;
        }
        const parts = [`${result.synced_count} new emails synced`];
        if (result.skipped_count && result.skipped_count > 0) {
          parts.push(`${result.skipped_count} duplicates skipped`);
        }
        return parts.join(", ") + windowDetails + ".";
      })();

      toast({
        title: "Sync complete",
        description: details,
      });
      if (result.history_id) {
        updateStoredUser({ gmail_history_id: result.history_id });
        setCurrentUser((prev) => (prev ? { ...prev, gmail_history_id: result.history_id } : prev));
      }
    },
    onError: (error: unknown) => {
      const message = error instanceof Error ? error.message : "Unable to sync emails";
      toast({ title: "Sync failed", description: message, variant: "destructive" });
    },
  });

  const isGmailConnected = Boolean(currentUser?.gmail_history_id);
  const gmailButtonPending = connectMutation.isPending || disconnectMutation.isPending;
  const gmailButtonLabel = isGmailConnected
    ? disconnectMutation.isPending
      ? "Disconnecting..."
      : "Disconnect Gmail"
    : connectMutation.isPending
      ? "Connecting..."
      : "Connect Gmail";
  const gmailButtonVariant = isGmailConnected ? "default" : "destructive";
  const gmailButtonClassName = isGmailConnected ? "bg-emerald-500 hover:bg-emerald-600 text-white" : "";
  const handleGmailButton = () => {
    if (isGmailConnected) {
      disconnectMutation.mutate();
    } else {
      connectMutation.mutate();
    }
  };
  const syncButtonDisabled = !isGmailConnected || isSyncing || gmailButtonPending;

  const handleSync = () => {
    if (!isGmailConnected) {
      toast({
        title: "Connect Gmail",
        description: "Link your Gmail account before running a sync.",
        variant: "destructive",
      });
      return;
    }

    const historyId = currentUser?.gmail_history_id ?? undefined;
    const months = clampMonths(monthsBack);
    const payload: SyncRequestPayload = {};
    if (historyId) {
      payload.history_id = historyId;
    }
    if (months) {
      payload.months = months;
    }
    payload.max_emails = maxEmails;
    runSync(payload);
  };

  const clampMonths = (value: number) => {
    if (Number.isNaN(value) || value <= 0) return 1;
    return Math.min(value, 24);
  };

  const handleEdit = (subscription: Subscription) => {
    setSelectedSubscription(subscription);
    setIsModalOpen(true);
  };

  const handleSave = (updatedSubscription: Subscription) => {
    setSubscriptions(subscriptions.map(sub => 
      sub.id === updatedSubscription.id ? updatedSubscription : sub
    ));
  };

  const filteredSubscriptions = subscriptions.filter(sub => {
    // Filter by subscription type
    if (subscriptionType !== "All" && sub.type !== subscriptionType) return false;

    // Filter by month
    if (month !== "all") {
      const billDate = new Date(sub.nextBillDate);
      const billMonth = (billDate.getMonth() + 1).toString();
      if (billMonth !== month) return false;
    }

    if (year !== "all") {
      const billYear = new Date(sub.nextBillDate).getFullYear().toString();
      if (billYear !== year) return false;
    }

    return true;
  });

  return (
    <div className="min-h-screen bg-background">
      {/* Header */}
      <header className="border-b bg-card">
        <div className="container mx-auto px-4 py-4">
          <div className="flex items-center justify-between">
            <div className="flex items-center space-x-3">
              <div className="h-10 w-10 rounded-lg bg-primary flex items-center justify-center">
                <DollarSign className="h-6 w-6 text-primary-foreground" />
              </div>
              <h1 className="text-2xl font-bold">Subscription Tracker</h1>
            </div>
            <div className="flex items-center space-x-3">
              <div className="flex items-center space-x-2">
                <Input
                  type="number"
                  min={1}
                  max={24}
                  value={monthsBack}
                  onChange={(event) => setMonthsBack(clampMonths(event.target.valueAsNumber))}
                  className="w-20"
                  placeholder="3"
                />
                <span className="text-sm text-muted-foreground">months</span>
              </div>
              <div className="flex items-center space-x-2">
                <Input
                  type="number"
                  min={1}
                  max={500}
                  value={maxEmails}
                  onChange={(event) => setMaxEmails(Math.min(Math.max(1, event.target.valueAsNumber || 50), 500))}
                  className="w-20"
                  placeholder="50"
                />
                <span className="text-sm text-muted-foreground">emails</span>
              </div>
              <Button
                onClick={handleGmailButton}
                disabled={gmailButtonPending}
                variant={gmailButtonVariant}
                size="sm"
                className={`min-w-[160px] ${gmailButtonClassName}`}
              >
                {gmailButtonLabel}
              </Button>
              <Button
                onClick={handleSync}
                disabled={syncButtonDisabled}
                variant="outline"
                size="sm"
              >
                <RefreshCw className={`h-4 w-4 mr-2 ${isSyncing ? 'animate-spin' : ''}`} />
                {isSyncing ? "Syncing..." : "Sync Emails"}
              </Button>
              <DropdownMenu>
                <DropdownMenuTrigger asChild>
                  <Button variant="ghost" size="icon" className="rounded-full">
                    <div className="h-8 w-8 rounded-full bg-primary/10 flex items-center justify-center">
                      <span className="text-sm font-medium text-primary">{userInitials}</span>
                    </div>
                  </Button>
                </DropdownMenuTrigger>
                <DropdownMenuContent align="end" className="w-48">
                  <DropdownMenuItem onClick={() => navigate("/settings")}>
                    <SettingsIcon className="h-4 w-4 mr-2" />
                    Settings
                  </DropdownMenuItem>
                  <DropdownMenuSeparator />
              <DropdownMenuItem
                onClick={() => {
                  clearAuth();
                  setCurrentUser(null);
                  navigate("/login", { replace: true });
                }}
              >
                <LogOut className="h-4 w-4 mr-2" />
                Sign Out
              </DropdownMenuItem>
                </DropdownMenuContent>
              </DropdownMenu>
            </div>
          </div>
        </div>
      </header>

      <main className="container mx-auto px-4 py-8">
        {/* Analytics Cards */}
        <div className="grid gap-4 md:grid-cols-2 lg:grid-cols-4 mb-8">
          <AnalyticsCard
            title="Active Subscriptions"
            value={analytics ? String(analytics.active_subscriptions) : "—"}
            subtitle="Currently tracking"
            icon={TrendingUp}
          />
          <AnalyticsCard
            title="Monthly Recurring"
            value={analytics
              ? new Intl.NumberFormat("en-US", {
                  style: "currency",
                  currency: analytics.monthly_recurring.currency,
                }).format(analytics.monthly_recurring.amount)
              : "—"}
            subtitle="Per month"
            icon={DollarSign}
            trend={analytics && analytics.monthly_trend
              ? { value: analytics.monthly_trend.label, isPositive: analytics.monthly_trend.percentage_change >= 0 }
              : undefined}
          />
          <AnalyticsCard
            title="Estimated Yearly"
            value={analytics
              ? new Intl.NumberFormat("en-US", {
                  style: "currency",
                  currency: analytics.estimated_yearly.currency,
                }).format(analytics.estimated_yearly.amount)
              : "—"}
            subtitle="Total annual spend"
            icon={Calendar}
          />
          <AnalyticsCard
            title="Highest Subscription"
            value={analytics
              ? new Intl.NumberFormat("en-US", {
                  style: "currency",
                  currency: analytics.highest_subscription.amount.currency,
                }).format(analytics.highest_subscription.amount.amount)
              : "—"}
            subtitle={analytics ? `${analytics.highest_subscription.vendor} - ${analytics.highest_subscription.interval}` : ""}
            icon={Award}
          />
        </div>

        {/* Filters */}
        <Card className="p-4 mb-6 shadow-card">
          <div className="flex flex-col sm:flex-row gap-4 items-start sm:items-center justify-between">
            <div className="flex flex-wrap gap-2">
              <Button
                variant={subscriptionType === "All" ? "default" : "outline"}
                size="sm"
                onClick={() => setSubscriptionType("All")}
              >
                All
              </Button>
              <Button
                variant={subscriptionType === "Recurring" ? "default" : "outline"}
                size="sm"
                onClick={() => setSubscriptionType("Recurring")}
              >
                Recurring
              </Button>
              <Button
                variant={subscriptionType === "One-Time" ? "default" : "outline"}
                size="sm"
                onClick={() => setSubscriptionType("One-Time")}
              >
                One-Time
              </Button>
            </div>
            <div className="flex gap-2">
              <Select value={month} onValueChange={setMonth}>
                <SelectTrigger className="w-[140px]">
                  <SelectValue placeholder="Month" />
                </SelectTrigger>
                <SelectContent>
                  <SelectItem value="all">All Months</SelectItem>
                  <SelectItem value="1">January</SelectItem>
                  <SelectItem value="2">February</SelectItem>
                  <SelectItem value="3">March</SelectItem>
                  <SelectItem value="4">April</SelectItem>
                  <SelectItem value="5">May</SelectItem>
                  <SelectItem value="6">June</SelectItem>
                  <SelectItem value="7">July</SelectItem>
                  <SelectItem value="8">August</SelectItem>
                  <SelectItem value="9">September</SelectItem>
                  <SelectItem value="10">October</SelectItem>
                  <SelectItem value="11">November</SelectItem>
                  <SelectItem value="12">December</SelectItem>
                </SelectContent>
              </Select>
              <Select value={year} onValueChange={setYear}>
                <SelectTrigger className="w-[140px]">
                  <SelectValue placeholder="Year" />
                </SelectTrigger>
                <SelectContent>
                  <SelectItem value="all">All Years</SelectItem>
                  <SelectItem value="2025">2025</SelectItem>
                  <SelectItem value="2024">2024</SelectItem>
                  <SelectItem value="2023">2023</SelectItem>
                </SelectContent>
              </Select>
            </div>
          </div>
        </Card>

        {/* Subscriptions Table */}
        <Card className="shadow-card">
          <div className="overflow-x-auto">
            <Table>
              <TableHeader>
                <TableRow>
                  <TableHead>Vendor</TableHead>
                  <TableHead>Amount</TableHead>
                  <TableHead>Type</TableHead>
                  <TableHead>Billing Interval</TableHead>
                  <TableHead>Next Bill Date</TableHead>
                  <TableHead className="text-right">Actions</TableHead>
                </TableRow>
              </TableHeader>
              <TableBody>
                {filteredSubscriptions.map((subscription) => (
                  <TableRow key={subscription.id}>
                    <TableCell className="font-medium">{subscription.vendor}</TableCell>
                    <TableCell>{subscription.amount}</TableCell>
                    <TableCell>
                      <Badge variant={subscription.type === "Recurring" ? "default" : "secondary"}>
                        {subscription.type}
                      </Badge>
                    </TableCell>
                    <TableCell>{subscription.interval}</TableCell>
                    <TableCell>{new Date(subscription.nextBillDate).toLocaleDateString()}</TableCell>
                    <TableCell className="text-right">
                      <DropdownMenu>
                        <DropdownMenuTrigger asChild>
                          <Button variant="ghost" size="icon">
                            <MoreVertical className="h-4 w-4" />
                          </Button>
                        </DropdownMenuTrigger>
                        <DropdownMenuContent align="end">
                          <DropdownMenuItem onClick={() => handleEdit(subscription)}>
                            Edit
                          </DropdownMenuItem>
                          <DropdownMenuItem className="text-destructive">
                            Delete
                          </DropdownMenuItem>
                        </DropdownMenuContent>
                      </DropdownMenu>
                    </TableCell>
                  </TableRow>
                ))}
              </TableBody>
            </Table>
          </div>
        </Card>
      </main>

      <SubscriptionModal
        subscription={selectedSubscription}
        isOpen={isModalOpen}
        onClose={() => {
          setIsModalOpen(false);
          setSelectedSubscription(null);
        }}
        onSave={handleSave}
      />
    </div>
  );
};

export default Dashboard;
