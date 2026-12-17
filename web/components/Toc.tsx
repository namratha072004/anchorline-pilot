// "On this page": plain anchor links to the sections below (no script needed).
export default function Toc({ items }: { items: { id: string; label: string }[] }) {
  return (
    <nav className="toc" aria-label="On this page">
      <p className="eyebrow">On this page</p>
      <ul>{items.map((i) => <li key={i.id}><a href={"#" + i.id}>{i.label}</a></li>)}</ul>
    </nav>
  );
}
