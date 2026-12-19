import { useCallback, useEffect, useState } from "react";
import { Armchair, Activity, RotateCcw, Accessibility, Snowflake, Lock, Check, Info, UserPlus } from "lucide-react";

const API = import.meta.env.VITE_API_URL || "https://8hxtuiyrvg.execute-api.ap-southeast-2.amazonaws.com";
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

function FloorPlan({ tables, byTable, selected, onSelect }) {
  const cols = tables.length > 12 ? 8 : 5, cw = 190, rh = 210;
  const rows = Math.ceil(tables.length / cols);
  return (
    <svg viewBox={`0 0 ${cols * cw} ${rows * rh + 30}`} className="plan" role="img" aria-label="Seating floor plan">
      {tables.map((t, i) => {
        const cx = (i % cols) * cw + cw / 2;
        const cy = Math.floor(i / cols) * rh + 100;
        const guests = byTable[t.id] || [];
        const flags = [t.accessible && "ACCESSIBLE", t.draft_free && "DRAFT-FREE"].filter(Boolean).join(" · ");
        return (
          <g key={t.id} className="tbl" onClick={() => onSelect(t.id)}>
            <circle cx={cx} cy={cy} r="44" className={"tbl-top" + (selected === t.id ? " sel" : "")} />
            {Array.from({ length: t.capacity }).map((_, k) => {
              const a = (k / t.capacity) * Math.PI * 2 - Math.PI / 2;
              const g = guests[k];
              const cls = !g ? "seat empty" : g.wheelchair ? "seat wc" : g.needs_warm ? "seat warm" : "seat";
              return (
                <circle key={k} cx={cx + Math.cos(a) * 62} cy={cy + Math.sin(a) * 62} r="9" className={cls}>
                  <title>{g ? `${g.name} (${g.group})` : "Empty seat"}</title>
                </circle>
              );
            })}
            <text x={cx} y={cy - 2} className="tnum" textAnchor="middle">{t.name.replace("Table ", "")}</text>
            <text x={cx} y={cy + 16} className="tcount" textAnchor="middle">{guests.length}/{t.capacity}</text>
            {flags && <text x={cx} y={cy + 94} className="tflag" textAnchor="middle">{flags}</text>}
          </g>
        );
      })}
    </svg>
  );
}

function Gantt({ events, vname }) {
  const items = events.map((e) => ({ ...e, s: toMin(e.start), d: Number(e.duration_min) }));
  if (!items.length) return null;
  const lo = Math.floor(Math.min(...items.map((i) => i.s)) / 60) * 60;
  const hi = Math.ceil(Math.max(...items.map((i) => i.s + i.d), ...items.filter((i) => i.deadline_end).map((i) => toMin(i.deadline_end))) / 60) * 60;
  const span = hi - lo;
  const pct = (m) => ((m - lo) / span) * 100;
  const vendors = [...new Set(items.map((i) => i.vendor))];
  const hours = [];
  for (let m = lo; m <= hi; m += 60) hours.push(m);
  return (
    <div className="gantt">
      <div className="g-head">
        <div />
        <div className="g-axis">{hours.map((h) => <span key={h} style={{ left: pct(h) + "%" }}>{fmt(h)}</span>)}</div>
      </div>
      {vendors.map((v, vi) => (
        <div className="g-row" key={v}>
          <div className="g-label">{vname[v] || v}</div>
          <div className="g-track">
            {hours.map((h) => <i key={h} className="g-grid" style={{ left: pct(h) + "%" }} />)}
            {items.filter((i) => i.vendor === v).map((i) => (
              <div key={i.id} className={"g-bar c" + (vi % 6)}
                style={{ left: pct(i.s) + "%", width: (i.d / span) * 100 + "%" }}
                title={`${i.name}  ${i.start}-${fmt(i.s + i.d)}`}>
                {i.fixed_start && <Lock size={11} />}
                <span>{i.name}</span>
              </div>
            ))}
            {items.filter((i) => i.vendor === v && i.deadline_end).map((i) => (
              <i key={"d" + i.id} className="g-deadline" style={{ left: pct(toMin(i.deadline_end)) + "%" }}
                title={`${i.name} must end by ${i.deadline_end}`} />
            ))}
          </div>
        </div>
      ))}
    </div>
  );
}

export default function App() {
  const [view, setView] = useState("seating");
  const [data, setData] = useState(null);
  const [seat, setSeat] = useState(null);
  const [text, setText] = useState(DEMO);
  const [ripple, setRipple] = useState(null);
  const [busy, setBusy] = useState("");
  const [err, setErr] = useState("");
  const [sel, setSel] = useState("t01");
  const [rsvp, setRsvp] = useState({ family: "Malhotra", size: "5", wheelchairs: "1", elders: "1" });
  const [rsvpRes, setRsvpRes] = useState(null);
  const [rsvpText, setRsvpText] = useState("");
  const [flow, setFlow] = useState(null);
  const [rsvpParsed, setRsvpParsed] = useState(null);
  const [wi, setWi] = useState(null);
  const [wiEvent, setWiEvent] = useState("baraat");
  const [edit, setEdit] = useState(null);
  const [risks, setRisks] = useState(null);

  const load = useCallback(async () => {
    try { setData(await call("/wedding")); } catch (e) { setErr(String(e.message || e)); }
  }, []);
  useEffect(() => { load(); }, [load]);
  useEffect(() => {
    if (view !== "ops") return;
    const t = setInterval(load, 5000);
    return () => clearInterval(t);
  }, [view, load]);

  useEffect(() => {
    if (view !== "ops") return;
    call("/schedule/risks").then(setRisks).catch(() => setRisks(null));
  }, [view, data]);

  async function act(name, fn) {
    setBusy(name); setErr("");
    if (["seat", "flow", "large", "reset", "rsvp"].includes(name)) setEdit(null);
    try { await fn(); } catch (e) { setErr(String(e.message || e)); }
    setBusy("");
  }

  const solveSeating = () => act("seat", async () => { setSeat(await call("/seating/solve", "POST")); await load(); });
  const runRipple = () => act("ripple", async () => setRipple(await call("/schedule/ripple", "POST", { text })));
  const runWhatIf = () => act("whatif", async () => setWi(await call("/schedule/whatif", "POST", { event: wiEvent })));
  const approve = (o) => act("approve", async () => {
    await call("/schedule/approve", "POST", { option_key: o.key, changes: ripple.changes, base_version: ripple.base_version });
    setRipple(null); await load();
  });
  const loadLarge = () => act("large", async () => {
    await call("/seed/large", "POST");
    setSeat(null); setRipple(null); setRsvpRes(null); setFlow(null); setSel("t01");
    await load();
  });

  const reset = () => act("reset", async () => { await call("/seed", "POST"); setSeat(null); setRipple(null); setRsvpRes(null); setFlow(null); await load(); });

  const moveGuest = (gid, tid) => act("move", async () => {
    const next = { ...(edit?.assignment || arr.assignment), [gid]: tid };
    const res = await call("/seating/validate", "POST", { assignment: next });
    setEdit({ assignment: next, res });
  });
  const saveEdit = () => act("save", async () => {
    await call("/seating/validate", "POST", { assignment: edit.assignment, save: true });
    setEdit(null); setSeat(null); await load();
  });
  const runFlow = () => act("flow", async () => {
    setFlow({ status: "RUNNING", steps: [] });
    const { execution_id } = await call("/seating/solve-flow", "POST");
    for (let i = 0; i < 40; i++) {
      await new Promise((r) => setTimeout(r, 1500));
      const st = await call("/seating/solve-flow/" + execution_id);
      setFlow(st);
      if (st.status !== "RUNNING") break;
    }
    setSeat(null); setRsvpRes(null); await load();
  });

  const parseRsvp = () => act("parse", async () => {
    const r = await call("/seating/rsvp/parse", "POST", { text: rsvpText });
    setRsvp({ family: r.family || rsvp.family, size: String(r.size ?? rsvp.size),
              wheelchairs: String(r.wheelchairs), elders: String(r.elders) });
    setRsvpParsed(r);
  });

  const submitRsvp = () => act("rsvp", async () => {
    const res = await call("/seating/rsvp", "POST", {
      family: rsvp.family, size: Number(rsvp.size),
      wheelchairs: Number(rsvp.wheelchairs), elders: Number(rsvp.elders),
    });
    setRsvpRes(res); setSeat(null);
    const first = (res.new_guest_ids || [])[0];
    if (first && res.assignment[first]) setSel(res.assignment[first]);
    await load();
  });

  if (!data) return <div className="loading">{err || "Setting up the mandap…"}</div>;

  const guests = data.guests || [];
  const gby = Object.fromEntries(guests.map((g) => [g.id, g]));
  const vname = Object.fromEntries((data.vendors || []).map((v) => [v.id, v.name]));
  const saved = (data.arrangements || [])[0];
  const arr0 = seat || (saved ? { ok: !(saved.violations || []).length, assignment: saved.assignment, notes: saved.notes || [], violations: saved.violations || [], cost: saved.cost } : null);
  const arr = edit ? { ...arr0, ok: edit.res.ok, assignment: edit.assignment, notes: edit.res.notes, violations: edit.res.violations, cost: edit.res.cost } : arr0;
  const byTable = {};
  if (arr?.assignment) for (const [gid, tid] of Object.entries(arr.assignment)) (byTable[tid] ||= []).push(gby[gid]);
  const tables = [...(data.tables || [])].sort((a, b) => a.id.localeCompare(b.id));
  const events = [...(data.events || [])].sort((a, b) => toMin(a.start) - toMin(b.start) || a.id.localeCompare(b.id));
  const runs = [...(data.runs || [])].sort((a, b) => b.created_at - a.created_at);
  const run = runs[0];
  const notes = run ? (data.notifications || []).filter((n) => n.run_id === run.run_id) : [];
  const mails = run ? (data.mails || []).filter((m) => m.run_id === run.run_id)
    .sort((a, b) => (a.created_at || "").localeCompare(b.created_at || "") || a.sk.localeCompare(b.sk)) : [];
  const selTable = tables.find((t) => t.id === sel);
  const selGuests = byTable[sel] || [];
  const downloadCsv = () => {
    if (!arr?.assignment) return;
    const tname = Object.fromEntries(tables.map((t) => [t.id, t.name]));
    const q = (v) => `"${String(v ?? "").replace(/"/g, '""')}"`;
    const rows = Object.entries(arr.assignment)
      .map(([gid, tid]) => ({ g: gby[gid], tid }))
      .filter((r) => r.g)
      .sort((a, b) => a.tid.localeCompare(b.tid) || a.g.name.localeCompare(b.g.name));
    const lines = [["Table", "Guest", "Group", "Age", "Wheelchair", "Needs warm spot"].map(q).join(",")];
    for (const r of rows) {
      lines.push([tname[r.tid] || r.tid, r.g.name, r.g.group, r.g.age,
        r.g.wheelchair ? "yes" : "", r.g.needs_warm ? "yes" : ""].map(q).join(","));
    }
    const blob = new Blob(["\ufeff" + lines.join("\r\n")], { type: "text/csv;charset=utf-8" });
    const url = URL.createObjectURL(blob);
    const a = document.createElement("a");
    a.href = url; a.download = "shaadi-os-seating.csv"; a.click();
    URL.revokeObjectURL(url);
  };
  const movedIds = new Set((rsvpRes?.moved || []).map((m) => m.id));
  const newIds = new Set(rsvpRes?.new_guest_ids || []);
  const fld = { display: "flex", flexDirection: "column", gap: 4, fontSize: 12 };
  const inp = { padding: "8px 10px", border: "1px solid var(--line)", borderRadius: 6, background: "transparent", font: "inherit", color: "inherit", width: 120 };

  return (
    <div className="shell">
      <aside className="sidebar">
        <div className="brand">
          <h1>SHAADI OS</h1>
          <p>Seating to last-minute chaos</p>
        </div>
        <nav className="nav">
          <button className={view === "seating" ? "on" : ""} onClick={() => setView("seating")}><Armchair size={17} /> Seating</button>
          <button className={view === "ops" ? "on" : ""} onClick={() => setView("ops")}><Activity size={17} /> Live ops</button>
        </nav>
        <div className="side-foot">
          <button className="btn ghost" disabled={!!busy} onClick={reset}><RotateCcw size={15} /> Reset demo</button>
          <button className="btn ghost" disabled={!!busy} onClick={loadLarge}>{busy === "large" ? "Loading 400 guests..." : "Load 400 guests"}</button>
        </div>
      </aside>

      <main className="main">
        <header className="page-h">
          <div>
            <h2>{view === "seating" ? "Seating plan" : "Live operations"}</h2>
            <p>{view === "seating"
              ? "Every guest placed, every rule checked. Where a wish cannot be met, we say why."
              : "Tell us what changed, in your own words. We recompute the day and ask before anyone is called."}</p>
          </div>
          <div className="stats">
            <div><b>{guests.length}</b><span>Guests</span></div>
            <div><b>{tables.length}</b><span>Tables</span></div>
            <div><b>{events.length}</b><span>Events</span></div>
            <div><b>{(data.vendors || []).length}</b><span>Vendors</span></div>
          </div>
        </header>

        {err && <div className="alert bad"><Info size={16} />{err}</div>}

        {view === "seating" && (
          <>
            <div className="toolbar">
              <button className="btn" disabled={!!busy} onClick={solveSeating}>{busy === "seat" ? "Seating everyone…" : "Seat the guests"}</button>
              <button className="btn ghost" disabled={!!busy} onClick={runFlow}>{busy === "flow" ? "Running workflow..." : "Run as workflow"}</button>
              {arr?.assignment && <button className="btn ghost" onClick={downloadCsv}>Download CSV</button>}
              {arr && <span className="muted">Penalty score <span className="mono">{arr.cost}</span> (lower is better)</span>}
            </div>
            {flow && (
              <div className={"alert " + (flow.status === "SUCCEEDED" ? "ok" : flow.status === "RUNNING" ? "warn" : "bad")}>
                {flow.status === "SUCCEEDED" ? <Check size={16} /> : <Info size={16} />}
                <span>
                  Step Functions: <b>{flow.status}</b>
                  {flow.steps?.length > 0 && <span className="mono"> {flow.steps.join(" > ")}</span>}
                  {flow.result?.summary && <> . {flow.result.summary}</>}
                  {flow.cause && <> . {flow.cause}</>}
                </span>
              </div>
            )}
            {seat?.issues?.map((i, k) => <div key={k} className="alert bad"><Info size={16} />Impossible: {i}</div>)}
            {arr?.ok && <div className="alert ok"><Check size={16} />All hard rules hold: capacity, wheelchair access, no conflicting pairs.</div>}
            {arr?.violations.map((v, k) => <div key={k} className="alert bad"><Info size={16} />{v}</div>)}

            <section className="panel" style={{ marginBottom: 20 }}>
              <div className="panel-h">
                <h3><UserPlus size={16} /> Late RSVP</h3>
                <span className="muted">A family just said yes? We adjust the plan with the fewest moves.</span>
              </div>
              <div className="toolbar" style={{ marginBottom: 12 }}>
                <input style={{ ...inp, flex: 1, width: "auto", minWidth: 220 }} value={rsvpText}
                  placeholder="e.g. Malhotra family ke 5 log aur aa rahe hain, ek wheelchair par"
                  onChange={(e) => setRsvpText(e.target.value)} />
                <button className="btn ghost" disabled={!!busy || !rsvpText.trim()} onClick={parseRsvp}>{busy === "parse" ? "Reading…" : "Fill the form"}</button>
              </div>
              {rsvpParsed && (
                <p className="muted" style={{ marginTop: 0 }}>
                  Read by <b>{rsvpParsed.parser}</b>. Check the fields below, then press Add and re-seat.
                  {rsvpParsed.missing.length > 0 && <> Could not find: <b>{rsvpParsed.missing.join(", ")}</b>, please fill it in.</>}
                </p>
              )}
              <div className="toolbar" style={{ marginBottom: 0, flexWrap: "wrap", alignItems: "flex-end" }}>
                <label style={fld}>Family name
                  <input style={{ ...inp, width: 160 }} value={rsvp.family} onChange={(e) => setRsvp({ ...rsvp, family: e.target.value })} />
                </label>
                <label style={fld}>Party size
                  <input style={inp} type="number" min="1" max="30" value={rsvp.size} onChange={(e) => setRsvp({ ...rsvp, size: e.target.value })} />
                </label>
                <label style={fld}>Wheelchair users
                  <input style={inp} type="number" min="0" value={rsvp.wheelchairs} onChange={(e) => setRsvp({ ...rsvp, wheelchairs: e.target.value })} />
                </label>
                <label style={fld}>Elders (need warm spot)
                  <input style={inp} type="number" min="0" value={rsvp.elders} onChange={(e) => setRsvp({ ...rsvp, elders: e.target.value })} />
                </label>
                <button className="btn" disabled={!!busy || !arr} onClick={submitRsvp}>{busy === "rsvp" ? "Adjusting the plan…" : "Add and re-seat"}</button>
              </div>
              {!arr && <p className="muted" style={{ marginBottom: 0 }}>Seat the guests first, then add late RSVPs.</p>}
              {rsvpRes && (
                <div style={{ marginTop: 14 }}>
                  <div className={"alert " + (rsvpRes.ok ? "ok" : "bad")}>{rsvpRes.ok ? <Check size={16} /> : <Info size={16} />}{rsvpRes.summary}</div>
                  <p className="muted">Newcomers placed: {Object.entries(rsvpRes.placed || {}).map(([k, v]) => `${v} at ${k}`).join(", ")}</p>
                  {rsvpRes.moved.length > 0 && (
                    <>
                      <p className="muted" style={{ marginBottom: 4 }}>Existing guests moved, only because a hard rule needed it:</p>
                      <ul className="notes">{rsvpRes.moved.map((m) => <li key={m.id}>{m.name}: {m.from_name} → <b>{m.to_name}</b></li>)}</ul>
                    </>
                  )}
                </div>
              )}
            </section>

            <div className="split">
              <section className="panel">
                <div className="panel-h">
                  <h3>Floor plan</h3>
                  <div className="legend">
                    <span><i style={{ background: "var(--ink-2)" }} />Guest</span>
                    <span><i style={{ background: "var(--gold)" }} />Wheelchair</span>
                    <span><i style={{ background: "var(--slate)" }} />Needs warm spot</span>
                    <span><i style={{ border: "1.5px solid var(--line)" }} />Empty</span>
                  </div>
                </div>
                <FloorPlan tables={tables} byTable={byTable} selected={sel} onSelect={setSel} />
                {!arr && <p className="muted">Nobody is seated yet. Press “Seat the guests”.</p>}
              </section>

              <aside>
                {selTable && (
                  <section className="panel">
                    <div className="panel-h">
                      <h3>{selTable.name}</h3>
                      <span className="chip">
                        {selTable.accessible && <><Accessibility size={13} /> Accessible </>}
                        {selTable.draft_free && <><Snowflake size={13} /> Draft-free </>}
                        <span className="mono">{selGuests.length}/{selTable.capacity}</span>
                      </span>
                    </div>
                    {selGuests.length === 0
                      ? <p className="muted">No one seated here yet.</p>
                      : <ul className="roster">
                          {selGuests.map((g) => (
                            <li key={g.id}>
                              <span>{g.name} <span className="muted">· {g.group}</span>
                                {movedIds.has(g.id) && <span className="chip" style={{ marginLeft: 6 }}>moved</span>}
                                {newIds.has(g.id) && <span className="chip" style={{ marginLeft: 6 }}>new</span>}</span>
                              <span className="chip">
                                {g.wheelchair && <Accessibility size={13} />}
                                {g.needs_warm && <Snowflake size={13} />}
                                <span className="mono">{g.age}</span>
                              </span>
                            </li>
                          ))}
                        </ul>}
                  </section>
                )}
                {arr?.assignment && selGuests.length > 0 && (
                  <section className="panel">
                    <div className="panel-h">
                      <h3>Edit seating</h3>
                      <span className="muted">Move a guest and every rule is re-checked</span>
                    </div>
                    {selGuests.map((g) => (
                      <div className="vrow" key={g.id} style={{ gridTemplateColumns: "1fr auto" }}>
                        <span>{g.name}</span>
                        <select style={inp} value={sel} disabled={!!busy} onChange={(e) => moveGuest(g.id, e.target.value)}>
                          {tables.map((t) => <option key={t.id} value={t.id}>{t.name} ({(byTable[t.id] || []).length}/{t.capacity})</option>)}
                        </select>
                      </div>
                    ))}
                    {edit && !edit.res.ok && <div className="alert bad"><Info size={16} />{edit.res.violations.slice(0, 3).join(" | ")}</div>}
                    {edit && (
                      <div className="toolbar" style={{ marginTop: 12, marginBottom: 0 }}>
                        <button className="btn" disabled={!!busy || !edit.res.ok} onClick={saveEdit}>Save this arrangement</button>
                        <button className="btn ghost" onClick={() => setEdit(null)}>Discard changes</button>
                      </div>
                    )}
                  </section>
                )}
                {arr?.notes.length > 0 && (
                  <section className="panel">
                    <div className="panel-h"><h3>Why some wishes were not met</h3></div>
                    <ul className="notes">{arr.notes.map((n, k) => <li key={k}>{n}</li>)}</ul>
                  </section>
                )}
              </aside>
            </div>
          </>
        )}

        {view === "ops" && (
          <section className="panel" style={{ marginBottom: 20 }}>
            <div className="stats">
              <div><b>{notes.length ? notes.filter((n) => n.status === "confirmed").length + "/" + notes.length : "-"}</b><span>Vendors confirmed</span></div>
              <div><b>{risks ? risks.high : "-"}</b><span>High risks</span></div>
              <div><b>{risks ? risks.medium : "-"}</b><span>Medium risks</span></div>
              <div><b>{run ? run.status.replaceAll("_", " ") : "no change yet"}</b><span>Last run</span></div>
              <div><b>{arr ? arr.cost : "-"}</b><span>Seating penalty</span></div>
            </div>
          </section>
        )}

        {view === "ops" && (
          <>
            <section className="panel">
              <div className="panel-h"><h3>What changed?</h3></div>
              <textarea value={text} onChange={(e) => setText(e.target.value)}
                placeholder="e.g. Baraat 30 minutes late hai, DJ 11 baje tak khatam karna hai" />
              <div className="toolbar" style={{ marginTop: 12, marginBottom: 0 }}>
                <button className="btn" disabled={!!busy} onClick={runRipple}>{busy === "ripple" ? "Working it out…" : "Plan the ripple"}</button>
                <button className="btn ghost" onClick={() => setText(DEMO)}>Demo sentence</button>
                <button className="btn ghost" onClick={() => setText(BIG)}>Big delay</button>
              </div>
              {ripple && (
                <p className="muted" style={{ marginBottom: 0 }}>
                  Read by <b>{ripple.parser}</b>{ripple.fallback_reason ? ` (fallback: ${ripple.fallback_reason})` : ""}:{" "}
                  <span className="mono">{ripple.changes.map((c) => JSON.stringify(c)).join("  ")}</span>
                </p>
              )}
              {ripple?.unmatched?.length > 0 && <div className="alert warn" style={{ marginTop: 12 }}><Info size={16} />Could not understand: {ripple.unmatched.join(" | ")}</div>}
            </section>

            {ripple?.plan && (
              <>
                {!ripple.plan.feasible && <div className="alert bad" style={{ marginTop: 20 }}><Info size={16} />No option satisfies every rule. Each one below shows what gives way.</div>}
                <div className="opts">
                  {ripple.plan.options.map((o, i) => (
                    <section className="panel" key={o.key} style={{ marginTop: 0 }}>
                      <div className="opt-k">Option {String.fromCharCode(65 + i)}</div>
                      <h3 style={{ margin: "4px 0 12px" }}>{o.label}</h3>
                      <div className={"alert " + (o.conflicts.length ? "warn" : "ok")}>
                        {o.conflicts.length ? <Info size={16} /> : <Check size={16} />}{o.trade_off}
                      </div>
                      <ul className="diff">
                        {o.changed.map((c) => (
                          <li key={c.id}><span>{c.name}</span><span className="mono">{c.old_start}-{c.old_end} → <b>{c.start}-{c.end}</b></span></li>
                        ))}
                      </ul>
                      <p className="muted">Only these vendors will hear from us: {o.affected_vendors.map((v) => vname[v] || v).join(", ") || "nobody"}</p>
                      <button className="btn" disabled={!!busy} onClick={() => approve(o)}>{busy === "approve" ? "Sending…" : "Approve and notify"}</button>
                    </section>
                  ))}
                </div>
              </>
            )}
            {ripple && !ripple.plan && <div className="alert warn" style={{ marginTop: 20 }}><Info size={16} />No schedule change found in that message.</div>}

            {risks && (
              <section className="panel" style={{ marginTop: 20 }}>
                <div className="panel-h">
                  <h3>Risk radar</h3>
                  <span className="muted">Tight spots found before anything goes wrong</span>
                </div>
                {risks.risks.length === 0
                  ? <div className="alert ok"><Check size={16} />No tight spots in today's plan.</div>
                  : risks.risks.slice(0, 8).map((r, k) => (
                      <div key={k} className={"alert " + (r.level === "high" ? "bad" : "warn")}><Info size={16} />{r.message}</div>
                    ))}
                {risks.risks.length > 8 && <p className="muted">and {risks.risks.length - 8} more</p>}
              </section>
            )}

            {run && (
              <section className="panel" style={{ marginTop: 20 }}>
                <div className="panel-h">
                  <h3>Vendor confirmations</h3>
                  <span className={"status " + (run.status === "all_confirmed" ? "confirmed" : run.status === "escalated" ? "escalated" : "waiting")}>{run.status.replaceAll("_", " ")}</span>
                </div>
                <p className="muted" style={{ marginTop: 0 }}>{run.trade_off}</p>
                {notes.map((n) => (
                  <div className="vrow" key={n.sk}>
                    <b>{n.vendor_name}</b>
                    <span className={"status " + (n.status === "confirmed" ? "confirmed" : n.escalated ? "escalated" : "waiting")}>
                      {n.status === "confirmed" ? "confirmed" : n.escalated ? "escalated" : "waiting"}
                    </span>
                    <span className="muted mono">{n.confirmed_at ? "confirmed " + n.confirmed_at : n.notified_at ? "emailed " + n.notified_at : ""}</span>
                  </div>
                ))}
              </section>
            )}

            {mails.length > 0 && (
              <section className="panel" style={{ marginTop: 20 }}>
                <div className="panel-h">
                  <h3>Email outbox</h3>
                  <span className="muted">What each vendor and the planner received</span>
                </div>
                {mails.map((m) => (
                  <div className="vrow" key={m.sk} style={{ gridTemplateColumns: "1fr", gap: 6 }}>
                    <div><b>{m.to}</b> <span className="muted mono">{m.subject}</span></div>
                    <pre className="mono" style={{ whiteSpace: "pre-wrap", margin: 0, color: "var(--ink-2)" }}>{m.body}</pre>
                    {m.link && <a className="btn ghost" style={{ width: "fit-content", textDecoration: "none" }} href={m.link} target="_blank" rel="noreferrer">Open vendor page</a>}
                  </div>
                ))}
              </section>
            )}

            <section className="panel" style={{ marginTop: 20 }}>
              <div className="panel-h">
                <h3>How late can it be?</h3>
                <span className="muted">Replays the whole day with one event running late. Nothing is saved or sent.</span>
              </div>
              <div className="toolbar" style={{ marginBottom: 0 }}>
                <select style={inp} value={wiEvent} onChange={(e) => { setWiEvent(e.target.value); setWi(null); }}>
                  {events.map((e) => <option key={e.id} value={e.id}>{e.name}</option>)}
                </select>
                <button className="btn" disabled={!!busy} onClick={runWhatIf}>{busy === "whatif" ? "Replaying the day…" : "Find the breaking point"}</button>
              </div>
              {wi && (
                <div style={{ marginTop: 14 }}>
                  <div className={"alert " + (wi.safe_without_trimming === null ? "ok" : "warn")}>
                    {wi.safe_without_trimming === null ? <Check size={16} /> : <Info size={16} />}
                    <span>
                      {wi.name}:{" "}
                      {wi.safe_without_trimming === null
                        ? `nothing breaks even at ${wi.max_min} min late.`
                        : <>safe up to <b>{wi.safe_without_trimming} min</b> late as planned
                            {wi.safe_with_trimming !== null && wi.safe_with_trimming > wi.safe_without_trimming
                              && <>, <b>{wi.safe_with_trimming} min</b> if flexible events are shortened</>}.</>}
                    </span>
                  </div>
                  {wi.breaks.length > 0 && (
                    <ul className="notes">
                      {wi.breaks.map((b) => (
                        <li key={b.event + b.kind}>
                          {b.name} {b.kind === "fixed_start" ? "misses its fixed muhurat time" : "passes its deadline"} from <b>+{b.first_fails_at_min} min</b>
                        </li>
                      ))}
                    </ul>
                  )}
                  <p className="muted" style={{ marginBottom: 4 }}>Critical path today (zero spare time):</p>
                  <div>
                    {wi.slack.filter((s) => s.critical).map((s) => <span className="chip" key={s.id} style={{ marginRight: 6 }}>{s.name}</span>)}
                    {wi.slack.filter((s) => s.critical).length === 0 && <span className="muted">none</span>}
                  </div>
                </div>
              )}
            </section>

            <section className="panel" style={{ marginTop: 20 }}>
              <div className="panel-h">
                <h3>Run sheet</h3>
                <span className="muted"><Lock size={12} /> fixed muhurat · dashed red line = hard deadline</span>
              </div>
              <Gantt events={events} vname={vname} />
            </section>
          </>
        )}
      </main>
    </div>
  );
}