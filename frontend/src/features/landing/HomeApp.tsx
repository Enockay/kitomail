import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { useEffect } from "react";
import { createBrowserRouter, RouterProvider, useLocation } from "react-router-dom";
import { LandingPage } from "./LandingPage";

/** The app (sign in, trial sign-up, dashboard) lives on its own host; kitomailer.com is only the landing page. */
export const APP_ORIGIN: string = import.meta.env.VITE_APP_ORIGIN || "https://app.kitomailer.com";

function GoToApp() {
  const loc = useLocation();
  useEffect(() => { window.location.replace(APP_ORIGIN + loc.pathname + loc.search); }, [loc]);
  return null;
}

/** kitomailer.com in the browser: the pre-rendered landing page, made interactive. Links into the app leave for app.kitomailer.com. */
export function HomeApp() {
  const client = new QueryClient({ defaultOptions: { queries: { staleTime: 60_000 } } });
  const router = createBrowserRouter([
    { path: "/", element: <LandingPage /> },
    { path: "*", element: <GoToApp /> },
  ]);
  return <QueryClientProvider client={client}><RouterProvider router={router} /></QueryClientProvider>;
}
