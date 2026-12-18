import { useCallback, useEffect, useState } from "react";

const API = import.meta.env.VITE_API_URL;
const DEMO = "Baraat 30 minutes late hai. Photographer ko extra 15 minutes chahiye, but DJ has to finish by 11 PM.";
const BIG = "Baraat 90 minutes late hai";

const toMin = (t) => { const [h, m] = t.split(":").map(Number); const v = h * 60 + m; return v < 360 ? v + 1440 : v; };
const fmt = (m) => { m %= 1440; return `${String(Math.floor(m / 60)).padStart(2, "0")}:${String(m % 60).padStart(2, "0")}`; };

async function call(path, method = "GET", body) {
  const r = await fetch(API + path, {
    method,
    headers: body ? { "Content-Type": "application/json" } : undefined,
    body: body ? JSON.stringify(body) : undefined,
  });
  const j = await r.json();
  if (!r.ok) throw new Error(j.error || j.message || String(r.status));
  return j;
}

const CSS = `
.wrap{max-width:1100px;margin:0 auto;padding:16px}
h1{margin:0;font-size:26px;color:#8c1d2c} .sub{color:#7a6a63;margin:2px 0 12px}
.bar{display:flex;gap:8px;flex-wrap:wrap;align-items:center;margin:12px 0}
.tab,.btn{border:0;border-radius:8px;padding:9px 16px;font-size:15px;cursor:pointer}
.tab{background:#eadfd5;color:#2b2220} .tab.on{background:#8c1d2c;color:#fff}
.btn{background:#8c1d2c;color:#fff} .btn.alt{background:#fff;color:#8c1d2c;border:1px solid #8c1d2c}
.btn:disabled{opacity:.5;cursor:wait}
.grid{display:grid;grid-template-columns:repeat(auto-fill,minmax(230px,1fr));gap:12px}
.card{background:#fff;border-radius:12px;padding:12px;box-shadow:0 1px 3px #0002}
.card h3{margin:0 0 6px;font-size:16px}
.tag{display:inline-block;font-size:11px;border-radius:6px;padding:1px 6px;margin-left:4px;background:#eadfd5}
.g{font-size:13px;padding:2px 0;border-bottom:1px dashed #eee}
.err{background:#fde8e8;color:#8a1c1c;padding:8px 12px;border-radius:8px;margin:8px 0}
.ok{background:#e6f4ea;color:#1e6b34;padding:8px 12px;border-radius:8px;margin:8px 0}
.warn{background:#fff4d6;color:#7a5a00;padding:8px 12px;border-radius:8px;margin:8px 0}
.row{display:flex;gap:10px;padding:6px 0;border-bottom:1px solid #f0e8e0;font-size:14px}
.row b{min-width:110px} .muted{color:#7a6a63;font-size:12px}
textarea{width:100%;box-sizing:border-box;border-radius:8px;border:1px solid #cdbfb4;padding:10px;font-size:15px;min-height:70px}
.opts{display:grid;grid-template-columns:repeat(auto-fit,minmax(320px,1fr));gap:12px;margin-top:10px}
.pill{display:inline-block;padding:2px 10px;border-radius:99px;font-size:12px;color:#fff}
.pill.pending{background:#d38b00}.pill.confirmed{background:#1e8a45}.pill.escalated{background:#b4232a}
ul{margin:6px 0;padding-left:18px}
`;

export default function App() {
  const [tab, setTab] = useState("seating");
  const [data, setData] = useState(null);
  const [seat, setSeat] = useState(null);
  const [text, setText] = useState(DEMO);
  const [ripple, setRipple] = useState(null);
  const [busy, setBusy] = useState("");
  const [err, setErr] = useState("");

  const load = useCallback(async () => {
    try { setData(await call("/wedding")); } catch (e) { setErr(String(e.message || e)); }
  }, []);
  useEffect(() => { load(); }, [load]);
  useEffect(() => {
    if (tab !== "ops") return;
    const t = setInterval(load, 5000);
    return () => clearInterval(t);
  }, [tab, load]);

  async function act(name, fn) {
    setBusy(name); setErr("");
    try { await fn(); } catch (e) { setErr(String(e.message || e)); }
    setBusy("");
  }

  const solveSeating = () => act("seat", async () => { setSeat(await call("/seating/solve", "POST")); await load(); });
  const runRipple = () => act("ripple", async () => setRipple(await call("/schedule/ripple", "POST", { text })));
  const approve = (o) => act("approve", async () => {
    await call("/schedule/approve", "POST", { option_key: o.key, changes: ripple.changes });
    setRipple(null); await load();
  });
  const reset = () => act("reset", async () => { await call("/seed", "POST"); setSeat(null); setRipple(null); await load(); });

  if (!data) return <div className="wrap"><style>{CSS}</style>{err ? <div className="err">{err}</div> : "Loading..."}</div>;

  const guests = data.guests || [];
  const gby = Object.fromEntries(guests.map((g) => [g.id, g]));
  const vname = Object.fromEntries((data.vendors || []).map((v) => [v.id, v.name]));
  const saved = (data.arrangements || [])[0];
  const arr = seat || (saved ? { ok: !(saved.violations || []).length, assignment: saved.assignment, notes: saved.notes || [], violations: saved.violations || [], cost: saved.cost } : null);
  const byTable = {};
  if (arr?.assignment) for (const [gid, tid] of Object.entries(arr.assignment)) (byTable[tid] ||= []).push(gby[gid]);
  const tables = [...(data.tables || [])].sort((a, b) => a.id.localeCompare(b.id));
  const events = [...(data.events || [])].sort((a, b) => toMin(a.start) - toMin(b.start) || a.id.localeCompare(b.id));
  const runs = [...(data.runs || [])].sort((a, b) => b.created_at - a.created_at);
  const run = runs[0];
  const notes = run ? (data.notifications || []).filter((n) => n.run_id === run.run_id) : [];

  return (
    <div className="wrap">
      <style>{CSS}</style>
      <h1>SHAADI OS</h1>
      <div className="sub">Your wedding's brain, from seating plans to last-minute chaos. {guests.length} guests · {tables.length} tables · {events.length} events · {(data.vendors || []).length} vendors</div>
      <div className="bar">
        <button className={"tab" + (tab === "seating" ? " on" : "")} onClick={() => setTab("seating")}>Seating</button>
        <button className={"tab" + (tab === "ops" ? " on" : "")} onClick={() => setTab("ops")}>Live ops</button>
        <span style={{ flex: 1 }} />
        <button className="btn alt" disabled={!!busy} onClick={reset}>Reset demo</button>
      </div>
      {err && <div className="err">{err}</div>}

      {tab === "seating" && (
        <>
          <div className="bar">
            <button className="btn" disabled={!!busy} onClick={solveSeating}>{busy === "seat" ? "Solving..." : "Generate seating"}</button>
            {arr && <span className="muted">cost {arr.cost} (lower is better)</span>}
          </div>
          {seat && seat.issues?.length > 0 && seat.issues.map((i, k) => <div key={k} className="err">Impossible: {i}</div>)}
          {arr && arr.ok && <div className="ok">All hard rules satisfied: capacity, wheelchair access, no conflicting pairs.</div>}
          {arr && arr.violations.map((v, k) => <div key={k} className="err">{v}</div>)}
          <div className="grid">
            {tables.map((t) => (
              <div className="card" key={t.id}>
                <h3>{t.name}
                  {t.accessible && <span className="tag">♿ accessible</span>}
                  {t.draft_free && <span className="tag">❄ draft-free</span>}
                  <span className="tag">{(byTable[t.id] || []).length}/{t.capacity}</span>
                </h3>
                {(byTable[t.id] || []).map((g) => (
                  <div className="g" key={g.id}>{g.name} <span className="muted">{g.group}{g.wheelchair ? " ♿" : ""}{g.needs_warm ? " ❄" : ""}</span></div>
                ))}
                {!arr && <div className="muted">Press Generate seating</div>}
              </div>
            ))}
          </div>
          {arr && arr.notes.length > 0 && (
            <div className="card" style={{ marginTop: 12 }}>
              <h3>Why some wishes could not be met</h3>
              <ul>{arr.notes.map((n, k) => <li key={k} className="g">{n}</li>)}</ul>
            </div>
          )}
        </>
      )}

      {tab === "ops" && (
        <>
          <div className="card">
            <h3>Tell Shaadi OS what changed</h3>
            <textarea value={text} onChange={(e) => setText(e.target.value)} />
            <div className="bar">
              <button className="btn" disabled={!!busy} onClick={runRipple}>{busy === "ripple" ? "Thinking..." : "Plan the ripple"}</button>
              <button className="btn alt" onClick={() => setText(DEMO)}>Demo sentence</button>
              <button className="btn alt" onClick={() => setText(BIG)}>Big delay</button>
            </div>
            {ripple && (
              <>
                <div className="muted">Parsed by <b>{ripple.parser}</b>{ripple.fallback_reason ? ` (fallback: ${ripple.fallback_reason})` : ""}: {ripple.changes.map((c) => JSON.stringify(c)).join("  ")}</div>
                {ripple.unmatched?.length > 0 && <div className="warn">Could not understand: {ripple.unmatched.join(" | ")}</div>}
              </>
            )}
          </div>

          {ripple?.plan && (
            <>
              {!ripple.plan.feasible && <div className="err">No option satisfies every rule. Each option below shows what breaks.</div>}
              <div className="opts">
                {ripple.plan.options.map((o) => (
                  <div className="card" key={o.key}>
                    <h3>{o.label}</h3>
                    <div className={o.conflicts.length ? "warn" : "ok"}>{o.trade_off}</div>
                    <ul>{o.changed.map((c) => <li key={c.id} className="g">{c.name}: {c.old_start}-{c.old_end} → <b>{c.start}-{c.end}</b></li>)}</ul>
                    <div className="muted">Will notify only: {o.affected_vendors.map((v) => vname[v] || v).join(", ") || "nobody"}</div>
                    <div className="bar"><button className="btn" disabled={!!busy} onClick={() => approve(o)}>{busy === "approve" ? "Approving..." : "Approve this option"}</button></div>
                  </div>
                ))}
              </div>
            </>
          )}
          {ripple && !ripple.plan && <div className="warn">No schedule change found in that message.</div>}

          {run && (
            <div className="card" style={{ marginTop: 12 }}>
              <h3>Vendor confirmations <span className="pill pending" style={{ background: run.status === "all_confirmed" ? "#1e8a45" : run.status === "escalated" ? "#b4232a" : "#d38b00" }}>{run.status}</span></h3>
              <div className="muted">{run.trade_off}</div>
              {notes.map((n) => (
                <div className="row" key={n.sk}>
                  <b>{n.vendor_name}</b>
                  <span className={"pill " + (n.status === "confirmed" ? "confirmed" : n.escalated ? "escalated" : "pending")}>{n.status === "confirmed" ? "confirmed" : n.escalated ? "escalated" : "waiting"}</span>
                  <span className="muted">{n.confirmed_at ? "confirmed " + n.confirmed_at : n.notified_at ? "emailed " + n.notified_at : ""}</span>
                </div>
              ))}
            </div>
          )}

          <div className="card" style={{ marginTop: 12 }}>
            <h3>Live run sheet</h3>
            {events.map((e) => (
              <div className="row" key={e.id}>
                <b>{e.start}-{fmt(toMin(e.start) + Number(e.duration_min))}</b>
                <span>{e.name}</span>
                <span className="muted">{vname[e.vendor] || ""}{e.fixed_start ? " · fixed muhurat" : ""}{e.deadline_end ? ` · ends by ${e.deadline_end}` : ""}</span>
              </div>
            ))}
          </div>
        </>
      )}
    </div>
  );
}
