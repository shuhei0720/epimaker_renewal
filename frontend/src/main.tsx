import { QueryClientProvider } from "@tanstack/react-query";
import { StrictMode } from "react";
import { createRoot } from "react-dom/client";
import { RouterProvider } from "react-router";
import { router } from "./app/router.tsx";
import { prefetchOAuthProviders } from "./features/auth/oauthProviders.ts";
import "./index.css";
import { queryClient } from "./lib/queryClient.ts";

const root = document.getElementById("root");
if (!root) throw new Error("#root が見つからない");

prefetchOAuthProviders(queryClient);

createRoot(root).render(
  <StrictMode>
    <QueryClientProvider client={queryClient}>
      <RouterProvider router={router} />
    </QueryClientProvider>
  </StrictMode>,
);
