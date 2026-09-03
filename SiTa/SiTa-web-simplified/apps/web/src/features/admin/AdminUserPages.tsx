import { Edit3, Plus, RotateCcw, Search, Send, Unlink, UserX } from "lucide-react";
import { useEffect, useMemo, useState } from "react";
import { Link, useNavigate, useParams } from "react-router-dom";
import { EmptyState, ErrorState, LoadingSkeleton, Toast } from "../../shared/components/feedback";
import { Badge, Button, Card, ConfirmDialog, FormField, PageHeader, TextInput } from "../../shared/components/ui";
import type { AdminDirectory, ManagedUser, ManagedUserInput, UserStatus } from "../../shared/types/domain";
import { adminService } from "./admin.service";

const FACULTY = "Fakultas Informatika";
const PROGRAMS = [
  "S1 Informatika",
  "S1 Teknologi Informasi",
  "S1 Rekayasa Perangkat Lunak",
  "S1 Sains Data",
  "S2 Informatika",
];

const EMPTY_FORM: ManagedUserInput = {
  name: "",
  email: "",
  lecturerCode: "",
  faculty: FACULTY,
  studyProgram: PROGRAMS[0],
};

function errorMessage(caught: unknown, fallback: string): string {
  return caught instanceof Error ? caught.message : fallback;
}

export function AdminUsersPage() {
  const [users, setUsers] = useState<ManagedUser[]>([]);
  const [directory, setDirectory] = useState<AdminDirectory | null>(null);
  const [query, setQuery] = useState("");
  const [status, setStatus] = useState<UserStatus | "all">("all");
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [notice, setNotice] = useState<string | null>(null);
  const [selected, setSelected] = useState<ManagedUser | null>(null);
  const [pending, setPending] = useState(false);
  const [integrationTarget, setIntegrationTarget] = useState<ManagedUser | null>(null);

  const reload = async () => {
    setLoading(true);
    setError(null);
    try {
      const [accounts, source] = await Promise.all([
        adminService.listUsers(),
        adminService.directory(),
      ]);
      setUsers(accounts.filter((user) => user.role === "lecturer"));
      setDirectory(source);
    } catch (caught) {
      setError(errorMessage(caught, "Daftar dosen belum dapat dimuat."));
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    void reload();
  }, []);

  const filtered = useMemo(() => {
    const term = query.trim().toLowerCase();
    return users.filter((user) => {
      const matchesStatus = status === "all" || user.status === status;
      const matchesQuery = !term || [user.name, user.email, user.lecturerCode ?? "", user.studyProgram ?? ""]
        .some((value) => value.toLowerCase().includes(term));
      return matchesStatus && matchesQuery;
    });
  }, [query, status, users]);

  const toggleStatus = async () => {
    if (!selected) return;
    setPending(true);
    setError(null);
    try {
      if (selected.status === "active") {
        await adminService.deactivateUser(selected.id);
        setNotice(`${selected.name} dinonaktifkan. Riwayat event tetap disimpan.`);
      } else {
        await adminService.restoreUser(selected.id);
        setNotice(`${selected.name} diaktifkan kembali.`);
      }
      setSelected(null);
      await reload();
    } catch (caught) {
      setError(errorMessage(caught, "Status akun belum dapat diubah."));
    } finally {
      setPending(false);
    }
  };

  const revokeTelegram = async () => {
    if (!integrationTarget) return;
    setPending(true);
    try {
      await adminService.revokeIntegration(integrationTarget.id, "telegram");
      setNotice(`Tautan Telegram ${integrationTarget.name} dicabut. Dosen harus menautkan ulang melalui verifikasi resmi.`);
      setIntegrationTarget(null);
      await reload();
    } catch (caught) {
      setError(errorMessage(caught, "Tautan Telegram belum dapat dicabut."));
    } finally {
      setPending(false);
    }
  };

  return (
    <div className="space-y-7">
      <PageHeader
        eyebrow="Administrasi akun"
        title="Data dosen"
        description="Buat dan perbarui akun Web Scheduling. Menonaktifkan akun tidak menghapus event, availability, atau audit log."
        actions={<Link className="button-primary" to="/admin/users/new"><Plus size={17} /> Tambah dosen</Link>}
      />

      {notice && <Toast>{notice}</Toast>}
      {directory && (
        <Card className="flex flex-col gap-3 sm:flex-row sm:items-center sm:justify-between">
          <div>
            <p className="text-sm font-extrabold text-ink">Direktori dosen dari SiTa Sidang</p>
            <p className="mt-1 text-xs leading-5 text-muted">
              {directory.sync.status === "synced"
                ? `${directory.sync.recordCount} nama tersedia · sinkron terakhir ${new Date(directory.sync.syncedAt ?? "").toLocaleString("id-ID")}`
                : "Belum pernah disinkronkan. Akun web tetap dapat dikelola secara lokal."}
            </p>
          </div>
          <Badge tone={directory.sync.status === "synced" ? "success" : "warning"}>
            {directory.sync.status === "synced" ? "Direktori tersinkron" : "Belum tersinkron"}
          </Badge>
        </Card>
      )}

      <Card>
        <div className="grid gap-3 sm:grid-cols-[minmax(0,1fr)_220px]">
          <label className="relative">
            <span className="sr-only">Cari dosen</span>
            <Search className="pointer-events-none absolute left-3.5 top-1/2 -translate-y-1/2 text-muted" size={17} />
            <TextInput className="pl-10" value={query} onChange={(event) => setQuery(event.target.value)} placeholder="Cari nama, email, kode, atau prodi" />
          </label>
          <label>
            <span className="sr-only">Filter status akun</span>
            <select className="select" value={status} onChange={(event) => setStatus(event.target.value as UserStatus | "all")}>
              <option value="all">Semua status</option>
              <option value="active">Aktif</option>
              <option value="inactive">Nonaktif</option>
            </select>
          </label>
        </div>
      </Card>

      {loading ? <LoadingSkeleton rows={5} /> : error ? <ErrorState message={error} onRetry={() => void reload()} /> : filtered.length === 0 ? (
        <EmptyState title="Dosen tidak ditemukan" description="Ubah kata pencarian/filter, atau tambahkan akun dosen baru." />
      ) : (
        <Card className="overflow-hidden p-0">
          <div className="overflow-x-auto">
            <table className="w-full min-w-[900px]">
              <thead className="bg-black/[0.02] text-left text-[11px] font-bold uppercase tracking-wider text-muted">
                <tr><th className="px-5 py-3">Dosen</th><th className="px-5 py-3">Kode</th><th className="px-5 py-3">Program studi</th><th className="px-5 py-3">Status</th><th className="px-5 py-3">Telegram</th><th className="px-5 py-3 text-right">Aksi</th></tr>
              </thead>
              <tbody className="divide-y divide-line/40">
                {filtered.map((user) => (
                  <tr key={user.id} className={user.status === "inactive" ? "bg-black/[0.02]" : ""}>
                    <td className="px-5 py-4"><p className="text-sm font-bold text-ink">{user.name}</p><p className="text-xs text-muted">{user.email}</p></td>
                    <td className="px-5 py-4 text-sm font-bold text-ink">{user.lecturerCode ?? "—"}</td>
                    <td className="px-5 py-4 text-sm text-muted">{user.studyProgram ?? "—"}</td>
                    <td className="px-5 py-4"><Badge tone={user.status === "active" ? "success" : "neutral"}>{user.status === "active" ? "Aktif" : "Nonaktif"}</Badge></td>
                    <td className="px-5 py-4"><Badge tone={user.telegramLinked ? "success" : "warning"}>{user.telegramLinked ? "Terhubung" : "Belum"}</Badge></td>
                    <td className="px-5 py-4">
                      <div className="flex justify-end gap-2">
                        <Link className="button-secondary min-h-10 px-3 py-2" to={`/admin/users/${user.id}/edit`}><Edit3 size={15} /> Edit</Link>
                        {user.telegramLinked && <Button className="min-h-10 px-3 py-2" variant="secondary" onClick={() => setIntegrationTarget(user)}><Unlink size={15} /> Cabut Telegram</Button>}
                        <Button className="min-h-10 px-3 py-2" variant={user.status === "active" ? "danger" : "secondary"} onClick={() => setSelected(user)}>
                          {user.status === "active" ? <UserX size={15} /> : <RotateCcw size={15} />}
                          {user.status === "active" ? "Nonaktifkan" : "Aktifkan"}
                        </Button>
                      </div>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </Card>
      )}

      <ConfirmDialog
        open={Boolean(selected)}
        title={selected?.status === "active" ? "Nonaktifkan akun dosen?" : "Aktifkan kembali akun?"}
        description={selected?.status === "active"
          ? `${selected?.name} tidak dapat login dan semua sesi aktifnya dicabut. Data historis tidak dihapus.`
          : `${selected?.name} dapat kembali login, tetapi sesi lama tetap tidak berlaku.`}
        confirmLabel={selected?.status === "active" ? "Nonaktifkan" : "Aktifkan"}
        tone={selected?.status === "active" ? "danger" : "default"}
        pending={pending}
        onClose={() => !pending && setSelected(null)}
        onConfirm={() => void toggleStatus()}
      />
      <ConfirmDialog
        open={Boolean(integrationTarget)}
        title="Cabut tautan Telegram?"
        description={`Tautan ${integrationTarget?.name ?? "dosen"} akan dicabut tanpa menghapus akun atau riwayat. Admin tidak dapat mengisi ID Telegram secara manual.`}
        confirmLabel="Cabut tautan"
        tone="danger"
        pending={pending}
        onClose={() => !pending && setIntegrationTarget(null)}
        onConfirm={() => void revokeTelegram()}
      />
    </div>
  );
}

export function AdminUserFormPage() {
  const { id } = useParams();
  const editing = Boolean(id);
  const navigate = useNavigate();
  const [form, setForm] = useState<ManagedUserInput>(EMPTY_FORM);
  const [loading, setLoading] = useState(editing);
  const [submitting, setSubmitting] = useState(false);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    if (!id) return;
    void adminService.getUser(id)
      .then((user) => setForm({
        name: user.name,
        email: user.email,
        lecturerCode: user.lecturerCode ?? "",
        faculty: user.faculty ?? FACULTY,
        studyProgram: user.studyProgram ?? PROGRAMS[0],
      }))
      .catch((caught) => setError(errorMessage(caught, "Akun dosen tidak ditemukan.")))
      .finally(() => setLoading(false));
  }, [id]);

  const set = (field: keyof ManagedUserInput, value: string) => setForm((current) => ({ ...current, [field]: value }));

  const submit = async (event: React.FormEvent) => {
    event.preventDefault();
    setSubmitting(true);
    setError(null);
    try {
      const saved = editing && id
        ? await adminService.updateUser(id, form)
        : await adminService.createUser(form);
      navigate("/admin/users", { replace: true, state: { saved: saved.name } });
    } catch (caught) {
      setError(errorMessage(caught, "Akun dosen belum dapat disimpan."));
    } finally {
      setSubmitting(false);
    }
  };

  if (loading) return <LoadingSkeleton rows={5} />;
  return (
    <div className="mx-auto max-w-3xl space-y-7">
      <PageHeader eyebrow="Administrasi akun" title={editing ? "Edit akun dosen" : "Tambah akun dosen"} description="Kode dosen menghubungkan akun web dengan direktori SiTa Sidang. Jadwal dan availability tetap milik Web Scheduling." />
      {error && <ErrorState message={error} />}
      <Card>
        <form className="space-y-5" onSubmit={submit}>
          <FormField id="lecturer-name" label="Nama lengkap" required><TextInput id="lecturer-name" required minLength={2} value={form.name} onChange={(event) => set("name", event.target.value)} /></FormField>
          <div className="grid gap-5 sm:grid-cols-2">
            <FormField id="lecturer-email" label="Email kampus" required><TextInput id="lecturer-email" required type="email" value={form.email} onChange={(event) => set("email", event.target.value)} /></FormField>
            <FormField id="lecturer-code" label="Kode dosen" required hint="3 karakter"><TextInput id="lecturer-code" required minLength={3} maxLength={3} value={form.lecturerCode} onChange={(event) => set("lecturerCode", event.target.value.toUpperCase())} /></FormField>
          </div>
          <div className="grid gap-5 sm:grid-cols-2">
            <FormField id="lecturer-faculty" label="Fakultas" required><TextInput id="lecturer-faculty" required value={form.faculty} onChange={(event) => set("faculty", event.target.value)} /></FormField>
            <FormField id="lecturer-program" label="Program studi" required>
              <select id="lecturer-program" className="select" value={form.studyProgram} onChange={(event) => set("studyProgram", event.target.value)}>
                {PROGRAMS.map((program) => <option key={program}>{program}</option>)}
              </select>
            </FormField>
          </div>
          <div className="flex flex-col-reverse gap-3 border-t border-line/40 pt-5 sm:flex-row sm:justify-end">
            <Link className="button-secondary" to="/admin/users">Batal</Link>
            <Button type="submit" disabled={submitting}>{submitting ? "Menyimpan…" : "Simpan akun"}</Button>
          </div>
        </form>
      </Card>
      {editing && (
        <Card className="flex items-start gap-3">
          <Send className="mt-0.5 shrink-0 text-primary" size={18} />
          <p className="text-sm leading-6 text-muted">Telegram tidak diedit sebagai nomor atau username. Jika tautan bermasalah, cabut melalui aksi integrasi dan minta dosen menautkan ulang lewat alur verifikasi resmi.</p>
        </Card>
      )}
    </div>
  );
}
