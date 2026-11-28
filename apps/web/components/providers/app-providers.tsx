"use client";

import { ReactNode, useEffect, useState } from "react";
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { ThemeProvider } from "next-themes";
import { Toaster } from "sonner";
import { ApiError } from "lib/api-client";
import { API_BASE } from "lib/config";
import { SmoothScrollProvider } from "./smooth-scroll-provider";

function createQueryClient() {
  return new QueryClient({
    defaultOptions: {
      queries: {
        // Show cached data instantly when navigating back, instead of refetching every time
        staleTime: 60 * 1000,
        refetchOnWindowFocus: false,
        // Retrying a 4xx (including rate limits) cannot succeed, so only retry transient failures
        retry: (failureCount, error) => {
          const status = error instanceof ApiError ? error.status : undefined;
          if (status && status < 500) return false;
          return failureCount < 2;
        },
      },
    },
  });
}

export function AppProviders({ children }: { children: ReactNode }) {
  const [queryClient] = useState(createQueryClient);

  // Wake a sleeping backend as soon as the site opens, before the user needs the API
  useEffect(() => {
    fetch(`${API_BASE}/api/v1/health`, { cache: "no-store" }).catch(() => {});
  }, []);

  return (
    <QueryClientProvider client={queryClient}>
      <SmoothScrollProvider>
        <ThemeProvider attribute="class" defaultTheme="system" enableSystem>
          {children}
          <Toaster 
            richColors 
            toastOptions={{ 
              className: "border-2 border-black dark:border-white shadow-[4px_4px_0px_0px_rgba(0,0,0,1)] dark:shadow-[4px_4px_0px_0px_rgba(255,255,255,1)] font-bold rounded-xl" 
            }} 
          />
        </ThemeProvider>
      </SmoothScrollProvider>
    </QueryClientProvider>
  );
}
