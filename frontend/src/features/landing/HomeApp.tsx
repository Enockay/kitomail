import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { useEffect } from "react";
import { createBrowserRouter, Outlet, RouterProvider, ScrollRestoration, useLocation } from "react-router-dom";
import { DocsPage } from "@/features/docs/DocsPage";
import { LandingPage } from "./LandingPage";

/** The app (sign in, trial sign-up, dashboard) lives on its own host; kitomailer.com is the landing page and the API docs. */
export const APP_ORIGIN: string = import.meta.env.VITE_APP_ORIGIN || "https://app.kitomailer.com";

function GoToApp() {
  const loc = useLocation();
  useEffect(() => { window.location.replace(APP_ORIGIN + loc.pathname + loc.search); }, [loc]);
  return null;
}

/** kitomailer.com in the browser: the pre-rendered landing page or docs, made interactive. Links into the app leave for app.kitomailer.com. */
export function HomeApp() {
  const client = new QueryClient({ defaultOptions: { queries: { staleTime: 60_000 } } });
  const router = createBrowserRouter([
    {
      // ScrollRestoration: going from the docs to the home page (or back) starts at the top, as a new page would.
      element: <><ScrollRestoration /><Outlet /></>,
      children: [
        { path: "/", element: <LandingPage /> },
        { path: "/docs", element: <DocsPage /> },
        { path: "*", element: <GoToApp /> },
      ],
    },
  ]);
  return <QueryClientProvider client={client}><RouterProvider router={router} /></QueryClientProvider>;
}
