"use client";
import Link from "next/link";
import { usePathname } from "next/navigation";

const LINKS = [
  { href: "/anand", label: "Summary", sub: "Mr Anand" },
  { href: "/karthik", label: "Investment desk", sub: "Karthik" },
  { href: "/family/demo", label: "Family view", sub: "Clients" },
  { href: "/settings", label: "Settings", sub: "Rules" },
];

export default function NavLinks() {
  const path = usePathname() || "";
  return (
    <>
      {LINKS.map((l) => {
        const on = path === l.href || (l.href === "/family/demo" && path.startsWith("/family"));
        return (
          <Link key={l.href} href={l.href} className={"navlink" + (on ? " on" : "")} aria-current={on ? "page" : undefined}>
            <span>{l.label}</span><small>{l.sub}</small>
          </Link>
        );
      })}
    </>
  );
}
