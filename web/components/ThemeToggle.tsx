"use client";
import { useEffect, useState } from "react";

export default function ThemeToggle() {
  const [mode, setMode] = useState<"light" | "dark">("light");
  useEffect(() => {
    setMode((document.documentElement.getAttribute("data-theme") as any) || "light");
  }, []);
  function flip() {
    const next = mode === "dark" ? "light" : "dark";
    document.documentElement.setAttribute("data-theme", next);
    try { localStorage.setItem("theme", next); } catch (e) {}
    setMode(next);
  }
  return (
    <button className="toggle" onClick={flip} aria-label="Toggle light and dark theme">
      {mode === "dark" ? "☀ Light" : "☾ Dark"}
    </button>
  );
}
