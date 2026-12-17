import "./globals.css";
import Link from "next/link";
import { Fraunces, Inter, JetBrains_Mono } from "next/font/google";
import ThemeToggle from "@/components/ThemeToggle";
import NavLinks from "@/components/NavLinks";
import Ticker from "@/components/Ticker";

const display = Fraunces({ subsets: ["latin"], variable: "--font-display", display: "swap" });
const body = Inter({ subsets: ["latin"], variable: "--font-body", display: "swap" });
const mono = JetBrains_Mono({ subsets: ["latin"], variable: "--font-mono", display: "swap" });

export const dynamic = "force-dynamic";

export const metadata = { title: "Anchorline Capital: news-driven paper-trading pilot", description: "Live dashboard for the Anchorline paper-trading pilot (learning exercise, not investment advice)." };

// Runs before paint: use saved choice, else the system setting.
const themeScript = `try{var t=localStorage.getItem('theme');var qs=new URLSearchParams(location.search).get('theme');if(qs==='light'||qs==='dark')t=qs;if(!t){t=matchMedia('(prefers-color-scheme: dark)').matches?'dark':'light'}document.documentElement.setAttribute('data-theme',t)}catch(e){}`;

export default function Root({ children }: { children: React.ReactNode }) {
  return (
    <html lang="en" suppressHydrationWarning className={`${display.variable} ${body.variable} ${mono.variable}`}>
      <head><script dangerouslySetInnerHTML={{ __html: themeScript }} /></head>
      <body>
        <header className="top">
          <Link href="/" className="brand"><span className="logo" aria-hidden>⚓</span><span><span className="brand-name">Anchorline Capital</span><small>News-driven pilot · Paper account</small></span></Link>
          <nav><NavLinks /><ThemeToggle /></nav>
        </header>
        <Ticker />
        <main>{children}</main>
        <footer>Learning exercise, not investment advice. Paper money only: prices are real, money is not.</footer>
      </body>
    </html>
  );
}
