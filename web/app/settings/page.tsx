import { Card, Empty } from "@/components/ui";
import Hero from "@/components/Hero";
import { settings } from "@/lib/data";
import { GROUPS, FIXED } from "@/lib/settings_meta";
import { when } from "@/lib/db";

export const dynamic = "force-dynamic";
export const revalidate = 0;

const show = (v: any) => (Array.isArray(v) ? (v.length ? v.join(", ") : "none") : typeof v === "boolean" ? (v ? "yes" : "no") : String(v));

export default async function Settings() {
  const rows: any[] = await settings();
  const cur: any = Object.fromEntries(rows.map((r) => [r.key, r]));
  return (
    <>
      <Hero eyebrow="For the person responsible · Rules" title="Settings: the rules the system follows" lede={<>These are the live values the trading code reads on every run. They are shown here, not edited here: this dashboard has no login, so an edit box would let anyone change the pilot. To change a rule marked "email", send a plain email from squad_1@pg27.mesaschool.co to the system mailbox, for example "Please set the maximum position size per stock to 8%". The next run applies it (within about 20 minutes), replies, and the change shows up below and in the evening report. Out-of-range or unsafe requests are refused and reported.</>} />
      {GROUPS.map((g) => (
        <Card key={g.title} title={g.title}>
          <table><thead><tr><th>Rule</th><th>Now</th><th>Default</th><th>Email may set</th><th>Last changed</th></tr></thead><tbody>
            {g.items.map((m) => {
              const r = cur[m.key];
              const changed = r && r.changed_by !== "system-default";
              return (
                <tr key={m.key}>
                  <td>{m.label}<div className="small muted">{m.why}</div></td>
                  <td><b>{show(r ? r.value : m.def)}</b></td>
                  <td className="muted">{show(m.def)}</td>
                  <td>{m.email ? <span className="chip ok">{m.email}</span> : <span className="muted">code or owner only</span>}</td>
                  <td className="small muted">{changed ? <>{when(r.changed_at)}<div>{String(r.changed_by).replace(/^email:test_sender$/, "email (test)")}</div></> : "never"}</td>
                </tr>
              );
            })}
          </tbody></table>
        </Card>
      ))}
      <Card title="Fixed in code" note="Deliberately not changeable from the dashboard or by email.">
        {FIXED.length === 0 ? <Empty>None</Empty> : (
          <table><tbody>{FIXED.map((f) => <tr key={f.label}><td><b>{f.label}</b></td><td>{f.value}</td></tr>)}</tbody></table>)}
      </Card>
    </>
  );
}
