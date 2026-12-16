import "./globals.css";
import Link from "next/link";
import ThemeToggle from "@/components/ThemeToggle";

export const metadata = { title: "Anchorline Capital: news-driven paper-trading pilot", description: "Live dashboard for the Anchorline paper-trading pilot (learning exercise, not investment advice)." };

// Runs before paint: use saved choice, else the system setting.
const themeScript = `try{var t=localStorage.getItem('theme');if(!t){t=matchMedia('(prefers-color-scheme: dark)').matches?'dark':'light'}document.documentElement.setAttribute('data-theme',t)}catch(e){}`;

export default function Root({ children }: { children: React.ReactNode }) {
  return (
    <html lang="en" suppressHydrationWarning>
      <head><script dangerouslySetInnerHTML={{ __html: themeScript }} /></head>
      <body>
        <header className="top">
          <Link href="/" className="brand">Anchorline Capital <span className="muted">paper-trading pilot</span></Link>
          <nav>
            <Link href="/karthik">Karthik</Link>
            <Link href="/family/demo">Client family</Link>
            <Link href="/anand">Mr Anand</Link>
            <Link href="/settings">Settings</Link>
            <ThemeToggle />
          </nav>
        </header>
        <main>{children}</main>
        <footer>Learning exercise, not investment advice. Paper money only: prices are real, money is not.</footer>
      </body>
    </html>
  );
}
