import { useEffect, useState } from "react";

const API = import.meta.env.VITE_API_URL;

export default function App() {
  const [data, setData] = useState(null);
  const [error, setError] = useState("");
  const [tab, setTab] = useState("seating");

  useEffect(() => {
    fetch(`${API}/wedding`)
      .then((r) => r.json())
      .then(setData)
      .catch((e) => setError(String(e)));
  }, []);

  if (error) return <p style={{ padding: 24 }}>Error: {error}</p>;
  if (!data) return <p style={{ padding: 24 }}>Loading wedding...</p>;

  const events = [...data.events].sort((a, b) => a.start.localeCompare(b.start));

  return (
    <div style={{ fontFamily: "system-ui", maxWidth: 1000, margin: "0 auto", padding: 24 }}>
      <h1 style={{ marginBottom: 0 }}>SHAADI OS</h1>
      <p style={{ marginTop: 4, color: "#666" }}>
        Your wedding's brain, from seating plans to last-minute chaos.
      </p>
      <p>
        {data.guests.length} guests · {data.tables.length} tables · {events.length} events ·{" "}
        {data.vendors.length} vendors
      </p>

      <div style={{ display: "flex", gap: 8, marginBottom: 16 }}>
        {["seating", "timeline"].map((t) => (
          <button key={t} onClick={() => setTab(t)}
            style={{ padding: "8px 16px", fontWeight: tab === t ? 700 : 400 }}>
            {t === "seating" ? "Seating" : "Live Timeline"}
          </button>
        ))}
      </div>

      {tab === "seating" && (
        <>
          <h3>Tables</h3>
          <div style={{ display: "grid", gridTemplateColumns: "repeat(5, 1fr)", gap: 8 }}>
            {data.tables.map((t) => (
              <div key={t.id} style={{ border: "1px solid #ccc", borderRadius: 8, padding: 8 }}>
                <b>{t.name}</b>
                <div>Seats: {t.capacity}</div>
                {t.accessible && <div>♿ accessible</div>}
                {t.draft_free && <div>❄️ draft-free</div>}
              </div>
            ))}
          </div>
          <h3>Guests</h3>
          <table style={{ width: "100%", borderCollapse: "collapse" }}>
            <thead>
              <tr><th align="left">Name</th><th align="left">Group</th><th align="left">Age</th><th align="left">Needs</th></tr>
            </thead>
            <tbody>
              {data.guests.map((g) => (
                <tr key={g.id} style={{ borderTop: "1px solid #eee" }}>
                  <td>{g.name}</td><td>{g.group}</td><td>{g.age}</td>
                  <td>{g.wheelchair ? "♿ " : ""}{g.needs_warm ? "warm seat" : ""}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </>
      )}

      {tab === "timeline" && (
        <table style={{ width: "100%", borderCollapse: "collapse" }}>
          <thead>
            <tr><th align="left">Start</th><th align="left">Event</th><th align="left">Mins</th>
                <th align="left">Vendor</th><th align="left">Depends on</th></tr>
          </thead>
          <tbody>
            {events.map((e) => (
              <tr key={e.id} style={{ borderTop: "1px solid #eee" }}>
                <td>{e.start}</td>
                <td>{e.name}{e.fixed_start ? " 🔒" : ""}</td>
                <td>{e.duration_min}</td><td>{e.vendor}</td>
                <td>{e.depends_on.join(", ") || "-"}</td>
              </tr>
            ))}
          </tbody>
        </table>
      )}
    </div>
  );
}