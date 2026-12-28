import { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { api, fmtDate, PLATFORM_NAME } from "../api";
import PageHead from "../components/PageHead";
import { PageSkel } from "../components/States";

/** Every published post, newest first, with its date and URL. */
export default function Published() {
  const [rows, setRows] = useState<any[] | null>(null);
  const [err, setErr] = useState("");
  useEffect(() => {
    const load = async () => {
      try {
        const all: any[] = [];
        for (let offset = 0; ; offset += 500) {
          const { items } = await api<{ items: any[] }>("GET", `/api/publications?state=published&limit=500&offset=${offset}`);
          all.push(...items);
          if (items.length < 500) break;
        }
        all.sort((a, b) => String(b.finished_at || "").localeCompare(String(a.finished_at || "")));
        setRows(all); setErr("");
      } catch (e: any) { setErr(e.message); }
    };
    load(); const iv = setInterval(load, 60000); return () => clearInterval(iv);
  }, []);
  return (
    <div>
      <PageHead title="Published" sub="Every published post with its date and link." />
      {err && <div className="error" role="alert">{err}</div>}
      {!rows ? !err && <PageSkel /> : !rows.length ? <div className="muted">Nothing has been published yet.</div> : (
        <div style={{ overflowX: "auto" }}>
          <table className="grid">
            <thead><tr><th>Published date</th><th>Platform</th><th>Title</th><th>URL</th></tr></thead>
            <tbody>{rows.map((r) => (
              <tr key={r.id}>
                <td style={{ whiteSpace: "nowrap" }}>{r.finished_at ? fmtDate(r.finished_at) : "–"}</td>
                <td>{(PLATFORM_NAME as Record<string, string>)[r.platform] || r.platform}<div className="muted small">{r.account_label || r.account_name}</div></td>
                <td><Link to={`/exports/${r.export_id}`}>{r.metadata?.title || r.metadata?.caption || r.metadata?.text || `Export ${r.export_id}`}</Link></td>
                <td style={{ wordBreak: "break-all" }}>{/^https?:\/\//.test(r.external_url || "")
                  ? <a href={r.external_url} target="_blank" rel="noreferrer">{r.external_url}</a> : <span className="muted">no link</span>}</td>
              </tr>
            ))}</tbody>
          </table>
        </div>
      )}
    </div>
  );
}
