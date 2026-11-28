import type { Metadata, Viewport } from "next";
import { preconnect } from "react-dom";
import { API_BASE } from "lib/config";
import { Rajdhani } from "next/font/google";
import { AppProviders } from "components/providers/app-providers";
import { Navbar } from "components/layout/navbar";
import { Footer } from "components/layout/footer";
import { DisclaimerBanner } from "components/layout/disclaimer-banner";
import { AuroraBackground } from "components/layout/aurora-background";
import "styles/tailwind.css";

const rajdhani = Rajdhani({ 
  subsets: ["latin"],
  weight: ["300", "400", "500", "600", "700"]
});

export const viewport: Viewport = {
  themeColor: [
    { media: "(prefers-color-scheme: light)", color: "#ffffff" },
    { media: "(prefers-color-scheme: dark)", color: "#030712" }
  ],
  width: "device-width",
  initialScale: 1,
}

import { siteMetadata } from "config/metadata";

export const metadata: Metadata = siteMetadata;

export default function RootLayout({ children }: { children: React.ReactNode }) {
  // Open the connection to the API early (DNS + TLS) so the first request is faster
  preconnect(API_BASE);

  return (
    <html lang="en" suppressHydrationWarning>
      <body className={`${rajdhani.className} min-h-screen flex flex-col bg-white dark:bg-gray-950 text-slate-900 dark:text-slate-50 transition-colors duration-500 selection:bg-blue-500 selection:text-white`}>
        <AppProviders>
          <AuroraBackground />
          <Navbar />
          <main className="flex-grow flex flex-col relative z-10 w-full max-w-7xl mx-auto px-4 sm:px-6 lg:px-8">
            {children}
          </main>
          <DisclaimerBanner />
          <Footer />
        </AppProviders>
      </body>
    </html>
  );
}
