import { Search } from "lucide-react";
import { useEffect, useState } from "react";
import { EmptyState, ErrorState, LoadingSkeleton } from "../../shared/components/feedback";
import { Badge, Card, PageHeader, TextInput } from "../../shared/components/ui";
import type { AuditLogEntry } from "../../shared/types/domain";
import { adminService } from "./admin.service";

function actionLabel(action: string): string {
  return action
    .replaceAll(".", " ")
    .replace(/\b\w/g, (letter) => letter.toUpperCase());
}

export function AdminAuditPage() {
  const [query, setQuery] = useState("");
  const [logs, setLogs] = useState<AuditLogEntry[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    const timer = window.setTimeout(() => {
      setLoading(true);
      setError(null);
      void adminService.auditLogs(query)
        .then(setLogs)
        .catch((caught) => setError(caught instanceof Error ? caught.message : "Audit log belum dapat dimuat."))
        .finally(() => setLoading(false));
    }, query ? 250 : 0);
    return () => window.clearTimeout(timer);
  }, [query]);

  return (
    <div className="space-y-7">
      <PageHeader eyebrow="Jejak perubahan" title="Audit log admin" description="Setiap perubahan akun, availability, integrasi, event, dan sinkronisasi direktori dicatat bersama aktor dan waktunya." />
      <Card>
        <label className="relative block">
          <span className="sr-only">Cari audit log</span>
          <Search className="pointer-events-none absolute left-3.5 top-1/2 -translate-y-1/2 text-muted" size={17} />
          <TextInput className="pl-10" value={query} onChange={(event) => setQuery(event.target.value)} placeholder="Cari aksi atau ID target" />
        </label>
      </Card>
      {loading ? <LoadingSkeleton rows={5} /> : error ? <ErrorState message={error} /> : logs.length === 0 ? (
        <EmptyState title="Belum ada audit log" description="Perubahan yang dilakukan melalui backend production akan tampil di sini." />
      ) : (
        <Card className="overflow-hidden p-0">
          <ul className="divide-y divide-line/40">
            {logs.map((log) => (
              <li key={log.id} className="grid gap-3 px-5 py-4 sm:grid-cols-[minmax(0,1fr)_auto] sm:items-center">
                <div><div className="flex flex-wrap items-center gap-2"><p className="text-sm font-bold text-ink">{actionLabel(log.action)}</p><Badge>{log.targetType}</Badge></div><p className="mt-1 text-xs text-muted">{log.actor?.name ?? "Sistem"} · {log.targetId ?? "tanpa target"}</p></div>
                <time className="text-xs font-medium text-muted" dateTime={log.createdAt}>{new Date(log.createdAt).toLocaleString("id-ID")}</time>
              </li>
            ))}
          </ul>
        </Card>
      )}
    </div>
  );
}
