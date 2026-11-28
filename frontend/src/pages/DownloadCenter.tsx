import { useState } from "react";
import { useQuery } from "@tanstack/react-query";
import { Download, RefreshCw } from "lucide-react";
import api from "../services/api";

type ExportItem = {
  id: string; title: string; stage: string; available: boolean;
  run_id: string | null; filename: string | null; rows: number | null;
  size_bytes: number | null; provisional: boolean;
};

export default function DownloadCenter() {
  const [busy, setBusy] = useState<string | null>(null);
  const [error, setError] = useState("");
  const catalog = useQuery({
    queryKey: ["download-catalog"],
    queryFn: async ({ signal }) => (await api.get<{ items: ExportItem[] }>("/downloads", { signal })).data.items,
    refetchInterval: 30000,
  });
  async function save(item: ExportItem) {
    setBusy(item.id); setError("");
    try {
      const response = await api.get<Blob>(`/downloads/${item.id}`, {
        params: { run_id: item.run_id }, responseType: "blob", timeout: 120000,
      });
      const url = URL.createObjectURL(response.data);
      const link = document.createElement("a");
      link.href = url; link.download = item.filename ?? "export";
      document.body.appendChild(link); link.click(); link.remove();
      window.setTimeout(() => URL.revokeObjectURL(url), 1000);
    } catch (e) {
      setError(e instanceof Error ? e.message : "Download failed");
    } finally { setBusy(null); }
  }
  return <div className="space-y-6">
    <div className="flex flex-wrap items-center justify-between gap-4">
      <div><h1 className="text-2xl font-semibold text-white">Data Downloads</h1>
        <p className="mt-1 text-sm text-slate-400">Export published evidence and forecast artifacts.</p></div>
      <button onClick={() => void catalog.refetch()} className="flex items-center gap-2 rounded-lg border border-slate-700 px-4 py-2 text-sm text-slate-200"><RefreshCw size={16}/> Refresh</button>
    </div>
    <div className="rounded-xl border border-amber-500/30 bg-amber-500/5 p-4 text-sm text-amber-200">Provisional forecasts are not production-certified. The competition CSV must be independently validated against every test key before submission.</div>
    {catalog.isPending && <p className="text-slate-400">Loading published artifacts…</p>}
    {catalog.isError && <p role="alert" className="text-red-300">{catalog.error.message}</p>}
    {error && <p role="alert" className="text-red-300">{error}</p>}
    <div className="grid gap-4 md:grid-cols-2 xl:grid-cols-3">
      {catalog.data?.map(item => <section key={item.id} className="panel flex flex-col gap-4 p-5">
        <div className="flex items-center justify-between gap-2"><Download size={22} className="text-teal-400"/><span className="text-xs text-slate-400">{!item.available ? "Unavailable" : item.provisional ? "Provisional" : "Published"}</span></div>
        <h2 className="font-semibold text-white">{item.title}</h2>
        <p className="break-all text-xs text-slate-400">{item.filename ?? "Awaiting published artifact"}</p>
        <p className="text-xs text-slate-400">{item.rows?.toLocaleString() ?? "—"} rows · {item.size_bytes == null ? "—" : `${(item.size_bytes / 1048576).toFixed(2)} MB`}</p>
        <p className="break-all text-xs text-slate-500">Run: {item.run_id ?? "—"}</p>
        <button disabled={!item.available || busy !== null} onClick={() => void save(item)} className="mt-auto rounded-lg bg-teal-500/15 px-4 py-2 text-sm text-teal-300 disabled:opacity-40">{busy === item.id ? "Downloading…" : "Download artifact"}</button>
      </section>)}
    </div>
  </div>;
}
