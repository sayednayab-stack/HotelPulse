import type { Metadata } from "next";
import "./globals.css";
import { Sidebar } from "@/components/layout/Sidebar";
import { Header } from "@/components/layout/Header";
import { Providers } from "./providers";
import { CursorGlow } from "@/components/ui/CursorGlow";
import { PageTransitionWrapper } from "@/components/ui/PageTransitionWrapper";

export const metadata: Metadata = {
  title: "HotelPulse — Predict the Surge. Prepare Before It Peaks.",
  description:
    "Smart predictive intelligence platform for hotel management teams. Forecast booking surges before they happen.",
  icons: {
    icon: "/favicon.svg",
  },
};

export default function RootLayout({
  children,
}: {
  children: React.ReactNode;
}) {
  return (
    <html lang="en">
      <body className="min-h-screen">
        <Providers>
          <div className="flex h-screen overflow-hidden">
            <Sidebar />
            <div className="flex flex-1 flex-col overflow-hidden relative">
              <CursorGlow />
              <Header />
              <main className="flex-1 overflow-y-auto p-6 bg-gradient-to-br from-gray-50 via-gray-50/95 to-gray-100/70 bg-mesh-subtle relative z-[1]">
                <PageTransitionWrapper>
                  {children}
                </PageTransitionWrapper>
              </main>
            </div>
          </div>
        </Providers>
      </body>
    </html>
  );
}
