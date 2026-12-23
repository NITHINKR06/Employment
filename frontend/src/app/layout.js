import "./globals.css";
import ClientCookiesBanner from "./ClientCookiesBanner";
import BackendWakeupModal from "@/components/BackendWakeupModal/BackendWakeupModal";
import Providers from "./Providers";
import { SITE_NAME } from "@/lib/constants";

export const metadata = {
  title: SITE_NAME,
  description: "Get the job done. By someone you can trust.",
};

const THEME_INIT_SCRIPT = `
(function () {
  try {
    var stored = localStorage.getItem("theme");
    var theme = stored === "light" || stored === "dark"
      ? stored
      : (window.matchMedia("(prefers-color-scheme: dark)").matches ? "dark" : "light");
    if (theme === "dark") document.documentElement.classList.add("dark");
  } catch (e) {}
})();
`;

export default function RootLayout({ children }) {
  return (
    <html lang="en" suppressHydrationWarning>
      <head>
        <script dangerouslySetInnerHTML={{ __html: THEME_INIT_SCRIPT }} />
      </head>
      <body className="min-h-screen bg-background font-sans text-on-background antialiased">
        <BackendWakeupModal />
        <Providers>
          {children}
        </Providers>
        <ClientCookiesBanner />
      </body>
    </html>
  );
}
