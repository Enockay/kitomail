import { createBrowserRouter } from "react-router-dom";
import { AppShell } from "@/components/layout/AppShell";
import { DashboardPage } from "@/features/dashboard/DashboardPage";

function Placeholder({ title }: { title: string }) {
  return <h1 className="text-2xl font-semibold">{title}</h1>;
}

// Full route list in section 18.2. Guards (RequireAuth, RequireRole) are added with the auth module.
export const router = createBrowserRouter([
  {
    path: "/",
    element: <AppShell />,
    children: [
      { index: true, element: <DashboardPage /> },
      { path: "domains", element: <Placeholder title="Domains" /> },
      { path: "mailboxes", element: <Placeholder title="Mailboxes" /> },
      { path: "aliases", element: <Placeholder title="Aliases" /> },
      { path: "billing", element: <Placeholder title="Billing" /> },
      { path: "team", element: <Placeholder title="Team" /> },
    ],
  },
  { path: "/login", element: <Placeholder title="Sign in" /> },
  { path: "/setup/:token", element: <Placeholder title="Set up your mailbox" /> },
]);
