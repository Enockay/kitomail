import { createBrowserRouter, type RouteObject } from "react-router-dom";
import { RouteError } from "@/components/feedback/RouteError";
import { AppShell } from "@/components/layout/AppShell";
import { AliasesPage } from "@/features/aliases/AliasesPage";
import { ForgotPasswordPage } from "@/features/auth/ForgotPasswordPage";
import { LoginPage } from "@/features/auth/LoginPage";
import { RegisterPage } from "@/features/auth/RegisterPage";
import { ResetPasswordPage } from "@/features/auth/ResetPasswordPage";
import { VerifyEmailPage } from "@/features/auth/VerifyEmailPage";
import { DashboardPage } from "@/features/dashboard/DashboardPage";
import { AddDomainWizard } from "@/features/domains/AddDomainWizard";
import { DomainDetailPage } from "@/features/domains/DomainDetailPage";
import { DomainsPage } from "@/features/domains/DomainsPage";
import { MailboxDetailPage } from "@/features/mailboxes/MailboxDetailPage";
import { MailboxEmailPage } from "@/features/mailboxes/MailboxInbox";
import { MailboxesPage } from "@/features/mailboxes/MailboxesPage";
import { EmailApiPage } from "@/features/email-api/EmailApiPage";
import { LandingPage } from "@/features/landing/LandingPage";
import { PublicSetupPage } from "@/features/setup/PublicSetupPage";
import { BillingPage } from "@/features/billing/BillingPage";
import { BillingReturnPage } from "@/features/billing/BillingReturnPage";
import { AdminCustomerPage } from "@/features/admin/AdminCustomerPage";
import { AdminEmailApiPage } from "@/features/admin/AdminEmailApiPage";
import { AdminSupportPage } from "@/features/admin/AdminSupportPage";
import { AdminBackupsPage } from "@/features/admin/AdminBackupsPage";
import { HelpPage } from "@/features/support/HelpPage";
import { SupportPage } from "@/features/support/SupportPage";
import { AdminLayout, RequireAdmin } from "@/features/admin/AdminLayout";
import {
  AdminActivityPage, AdminCustomersPage, AdminOverviewPage, AdminPaymentsPage, AdminPlansPage, AdminSendingPage,
} from "@/features/admin/AdminPages";
import { RequireAuth, RequireRole } from "@/routes/guards";

function Placeholder({ title }: { title: string }) {
  return (
    <div>
      <h1 className="text-2xl font-semibold">{title}</h1>
      <p className="mt-2 text-sm text-muted">Coming in a later phase of the roadmap.</p>
    </div>
  );
}

const ADMIN = ["owner", "admin"];

// Route list from section 18.2.
const routes: RouteObject[] = [
  {
    path: "/",
    element: <RequireAuth><AppShell /></RequireAuth>,
    children: [
      { index: true, element: <DashboardPage /> },
      { path: "domains", element: <DomainsPage /> },
      { path: "domains/new", element: <RequireRole roles={ADMIN}><AddDomainWizard /></RequireRole> },
      { path: "domains/:id", element: <RequireRole roles={ADMIN}><DomainDetailPage /></RequireRole> },
      { path: "mailboxes", element: <MailboxesPage /> },
      { path: "mailboxes/:id", element: <MailboxDetailPage /> },
      { path: "mailboxes/:id/emails/:uid", element: <MailboxEmailPage /> },
      { path: "aliases", element: <AliasesPage /> },
      { path: "email-api", element: <EmailApiPage /> },
      { path: "billing", element: <BillingPage /> },
      { path: "billing/return", element: <BillingReturnPage /> },
      { path: "help", element: <HelpPage /> },
      { path: "support", element: <SupportPage /> },
      { path: "team", element: <Placeholder title="Team" /> },
      { path: "settings", element: <Placeholder title="Settings" /> },
    ],
  },
  {
    path: "/admin",
    element: <RequireAuth><RequireAdmin><AdminLayout /></RequireAdmin></RequireAuth>,
    children: [
      { index: true, element: <AdminOverviewPage /> },
      { path: "customers", element: <AdminCustomersPage /> },
      { path: "customers/:id", element: <AdminCustomerPage /> },
      { path: "plans", element: <AdminPlansPage /> },
      { path: "payments", element: <AdminPaymentsPage /> },
      { path: "email-api", element: <AdminEmailApiPage /> },
      { path: "sending", element: <AdminSendingPage /> },
      { path: "support", element: <AdminSupportPage /> },
      { path: "backups", element: <AdminBackupsPage /> },
      { path: "activity", element: <AdminActivityPage /> },
    ],
  },
  { path: "/welcome", element: <LandingPage /> },
  { path: "/login", element: <LoginPage /> },
  { path: "/register", element: <RegisterPage /> },
  { path: "/verify-email", element: <VerifyEmailPage /> },
  { path: "/forgot-password", element: <ForgotPasswordPage /> },
  { path: "/reset-password", element: <ResetPasswordPage /> },
  { path: "/setup/:token", element: <PublicSetupPage /> },
];

// Every top-level route shows a friendly error (and reloads after a deploy) instead of React Router's default.
export const router = createBrowserRouter(routes.map((r) => ({ errorElement: <RouteError />, ...r })));
