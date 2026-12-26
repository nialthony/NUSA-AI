import { useEffect, useState } from "react";
import { Search, Plus } from "lucide-react";
import { toast } from "sonner";
import { api, errText, tanggal } from "@/lib/api";
import { AdminLayout } from "@/components/AdminLayout";
import { Stat, Skeleton, ErrorBox, Badge, SectionTitle, Empty } from "@/components/Shared";

export default function AdminResidents() {
  const [residents, setResidents] = useState(null);
  const [households, setHouseholds] = useState([]);
  const [q, setQ] = useState("");
  const [rt, setRt] = useState("");
  const [err, setErr] = useState("");
  const [showForm, setShowForm] = useState(false);
  const [editingId, setEditingId] = useState(null);
  const [form, setForm] = useState({ name: "", rt: "09", phone: "", status: "Aktif", role_label: "Warga", household_id: "" });
  const [hhForm, setHhForm] = useState({ code: "", head_name: "", address: "", rt: "09", members_count: 1 });
  const [showHhForm, setShowHhForm] = useState(false);
  const [editingHhId, setEditingHhId] = useState(null);

  const load = () => {
    setErr("");
    Promise.all([api.get("/residents"), api.get("/households")])
      .then(([r, h]) => { setResidents(r.data); setHouseholds(h.data); })
      .catch((e) => { setErr(errText(e)); setResidents([]); });
  };

  useEffect(load, []);

  const submitResident = async (e) => {
    e.preventDefault();
    const payload = { ...form, household_id: form.household_id || null };
    try {
      if (editingId) { await api.patch(`/residents/${editingId}`, payload); toast.success("Data warga diperbarui"); }
      else { await api.post("/residents", payload); toast.success("Warga ditambahkan"); }
      setEditingId(null); setShowForm(false);
      setForm({ name: "", rt: "09", phone: "", status: "Aktif", role_label: "Warga", household_id: "" });
      load();
    } catch (e2) { toast.error(errText(e2)); }
  };

  const startEditResident = (r) => {
    setEditingId(r.id);
    setForm({ name: r.name, rt: r.rt, phone: r.phone || "", status: r.status,
              role_label: r.role_label, household_id: r.household_id || "" });
    setShowForm(true);
  };

  const removeResident = async (r) => {
    if (!window.confirm(`Hapus data warga "${r.name}"?`)) return;
    try { await api.delete(`/residents/${r.id}`); toast.success("Warga dihapus"); load(); }
    catch (e2) { toast.error(errText(e2)); }
  };

  const submitHousehold = async (e) => {
    e.preventDefault();
    const payload = { ...hhForm, members_count: Number(hhForm.members_count) || 1 };
    try {
      if (editingHhId) { await api.patch(`/households/${editingHhId}`, payload); toast.success("Rumah tangga diperbarui"); }
      else { await api.post("/households", payload); toast.success("Rumah tangga ditambahkan"); }
      setEditingHhId(null); setShowHhForm(false);
      setHhForm({ code: "", head_name: "", address: "", rt: "09", members_count: 1 });
      load();
    } catch (e2) { toast.error(errText(e2)); }
  };

  const startEditHousehold = (h) => {
    setEditingHhId(h.id);
    setHhForm({ code: h.code, head_name: h.head_name, address: h.address, rt: h.rt, members_count: h.members_count });
    setShowHhForm(true);
  };

  const removeHousehold = async (h) => {
    if (!window.confirm(`Hapus rumah tangga "${h.code}"?`)) return;
    try { await api.delete(`/households/${h.id}`); toast.success("Rumah tangga dihapus"); load(); }
    catch (e2) { toast.error(errText(e2)); }
  };

  const filtered = (residents || []).filter(
    (r) => (!q || r.name.toLowerCase().includes(q.toLowerCase())) && (!rt || r.rt === rt)
  );

  return (
    <AdminLayout>
      <p className="text-[11px] uppercase tracking-[0.22em] text-emerald-700">Data Kependudukan</p>
      <h1 className="mt-1.5 font-display text-3xl font-semibold tracking-tight">Data Warga</h1>

      <div className="mt-7 grid gap-4 sm:grid-cols-3">
        <Stat testId="res-stat-total" label="Warga Terdata" value={residents?.length ?? "—"} />
        <Stat testId="res-stat-kk" label="Kepala Keluarga" value={households.length} />
        <Stat testId="res-stat-active" label="Warga Aktif" value={(residents || []).filter((r) => r.status === "Aktif").length} accent />
      </div>

      <div className="mt-6 flex flex-wrap gap-2">
        <button data-testid="add-resident-btn"
          onClick={() => { setEditingId(null); setShowForm((o) => !o); }}
          className="inline-flex items-center gap-2 rounded-full bg-emerald-600 px-4 py-2 text-sm font-semibold text-white hover:bg-emerald-700 active:scale-95">
          <Plus className="h-4 w-4" /> Tambah Warga
        </button>
        <button data-testid="add-household-btn"
          onClick={() => { setEditingHhId(null); setShowHhForm((o) => !o); }}
          className="inline-flex items-center gap-2 rounded-full border border-slate-300 px-4 py-2 text-sm font-semibold text-slate-700 hover:bg-slate-50 active:scale-95">
          <Plus className="h-4 w-4" /> Tambah KK
        </button>
      </div>

      {showForm && (
        <form data-testid="resident-form" onSubmit={submitResident} className="nusa-card animate-rise mt-4 grid gap-3 p-5 sm:grid-cols-3">
          <input data-testid="resident-name-input" required value={form.name} placeholder="Nama warga"
            onChange={(e) => setForm((f) => ({ ...f, name: e.target.value }))}
            className="rounded-lg border border-slate-200 px-3 py-2 text-sm outline-none focus:border-emerald-400" />
          <select data-testid="resident-rt-input" value={form.rt}
            onChange={(e) => setForm((f) => ({ ...f, rt: e.target.value }))}
            className="rounded-lg border border-slate-200 bg-white px-3 py-2 text-sm outline-none focus:border-emerald-400">
            {["09", "04", "07", "11"].map((r) => <option key={r} value={r}>RT {r}</option>)}
          </select>
          <input data-testid="resident-phone-input" value={form.phone} placeholder="Telepon"
            onChange={(e) => setForm((f) => ({ ...f, phone: e.target.value }))}
            className="rounded-lg border border-slate-200 px-3 py-2 text-sm outline-none focus:border-emerald-400" />
          <select data-testid="resident-household-input" value={form.household_id}
            onChange={(e) => setForm((f) => ({ ...f, household_id: e.target.value }))}
            className="rounded-lg border border-slate-200 bg-white px-3 py-2 text-sm outline-none focus:border-emerald-400">
            <option value="">Tanpa KK</option>
            {households.map((h) => <option key={h.id} value={h.id}>{h.code} · {h.head_name}</option>)}
          </select>
          <select data-testid="resident-status-input" value={form.status}
            onChange={(e) => setForm((f) => ({ ...f, status: e.target.value }))}
            className="rounded-lg border border-slate-200 bg-white px-3 py-2 text-sm outline-none focus:border-emerald-400">
            {["Aktif", "Pindah", "Meninggal"].map((s) => <option key={s} value={s}>{s}</option>)}
          </select>
          <button data-testid="resident-submit-btn" type="submit"
            className="rounded-full bg-slate-900 px-4 py-2 text-sm font-semibold text-white hover:bg-slate-800 active:scale-95">
            {editingId ? "Simpan Perubahan" : "Tambah Warga"}
          </button>
        </form>
      )}

      {showHhForm && (
        <form data-testid="household-form" onSubmit={submitHousehold} className="nusa-card animate-rise mt-4 grid gap-3 p-5 sm:grid-cols-3">
          <input data-testid="household-code-input" required value={hhForm.code} placeholder="Kode KK, mis. KK-1025"
            onChange={(e) => setHhForm((f) => ({ ...f, code: e.target.value }))}
            className="rounded-lg border border-slate-200 px-3 py-2 text-sm outline-none focus:border-emerald-400" />
          <input data-testid="household-head-input" required value={hhForm.head_name} placeholder="Kepala keluarga"
            onChange={(e) => setHhForm((f) => ({ ...f, head_name: e.target.value }))}
            className="rounded-lg border border-slate-200 px-3 py-2 text-sm outline-none focus:border-emerald-400" />
          <input data-testid="household-address-input" required value={hhForm.address} placeholder="Alamat"
            onChange={(e) => setHhForm((f) => ({ ...f, address: e.target.value }))}
            className="rounded-lg border border-slate-200 px-3 py-2 text-sm outline-none focus:border-emerald-400" />
          <select data-testid="household-rt-input" value={hhForm.rt}
            onChange={(e) => setHhForm((f) => ({ ...f, rt: e.target.value }))}
            className="rounded-lg border border-slate-200 bg-white px-3 py-2 text-sm outline-none focus:border-emerald-400">
            {["09", "04", "07", "11"].map((r) => <option key={r} value={r}>RT {r}</option>)}
          </select>
          <input data-testid="household-members-input" type="number" min="1" value={hhForm.members_count}
            onChange={(e) => setHhForm((f) => ({ ...f, members_count: e.target.value }))}
            className="rounded-lg border border-slate-200 px-3 py-2 text-sm outline-none focus:border-emerald-400" />
          <button data-testid="household-submit-btn" type="submit"
            className="rounded-full bg-slate-900 px-4 py-2 text-sm font-semibold text-white hover:bg-slate-800 active:scale-95">
            {editingHhId ? "Simpan Perubahan" : "Tambah KK"}
          </button>
        </form>
      )}

      <div className="nusa-card mt-6 flex flex-wrap items-end gap-3 p-5">
        <div className="min-w-[220px] flex-1">
          <label htmlFor="search" className="text-[10px] uppercase tracking-wider text-slate-400">Cari Warga</label>
          <div className="relative mt-1">
            <Search className="absolute left-3 top-2.5 h-4 w-4 text-slate-400" />
            <input
              id="search" data-testid="resident-search-input" value={q} onChange={(e) => setQ(e.target.value)}
              placeholder="Nama warga..."
              className="w-full rounded-lg border border-slate-200 pl-9 pr-3 py-2 text-sm outline-none focus:border-emerald-400"
            />
          </div>
        </div>
        <div>
          <label htmlFor="rtf" className="text-[10px] uppercase tracking-wider text-slate-400">RT</label>
          <select
            id="rtf" data-testid="resident-rt-filter" value={rt} onChange={(e) => setRt(e.target.value)}
            className="mt-1 rounded-lg border border-slate-200 bg-white px-3 py-2 text-sm outline-none focus:border-emerald-400"
          >
            <option value="">Semua RT</option>
            {["09", "04", "07", "11"].map((r) => <option key={r} value={r}>RT {r}</option>)}
          </select>
        </div>
      </div>

      {err && <div className="mt-6"><ErrorBox message={err} onRetry={load} /></div>}

      <div className="mt-6">
        <SectionTitle overline="Tabel Warga" title={`${filtered.length} warga`} />
        {residents === null ? (
          <Skeleton className="h-64" />
        ) : filtered.length === 0 ? (
          <Empty title="Warga tidak ditemukan" hint="Coba kata kunci atau filter RT yang berbeda." />
        ) : (
          <div className="nusa-card overflow-x-auto">
            <table data-testid="residents-table" className="w-full min-w-[720px] text-sm">
              <thead>
                <tr className="border-b border-slate-200 text-left text-[10px] uppercase tracking-wider text-slate-400">
                  {["Nama", "KK", "RT/RW", "Telepon", "Peran", "Status", "Aktivitas Terakhir", "Aksi"].map((h) => (
                    <th key={h} className="px-5 py-3 font-medium">{h}</th>
                  ))}
                </tr>
              </thead>
              <tbody>
                {filtered.map((r, i) => (
                  <tr key={r.id} data-testid={`resident-row-${i}`} className="border-b border-slate-100 last:border-0 hover:bg-slate-50/70">
                    <td className="px-5 py-3 font-medium">{r.name}</td>
                    <td className="px-5 py-3 text-slate-600">{r.household}</td>
                    <td className="px-5 py-3 text-slate-600">{r.rt} / {r.rw}</td>
                    <td className="px-5 py-3 text-slate-600">{r.phone}</td>
                    <td className="px-5 py-3 text-slate-600">{r.role_label}</td>
                    <td className="px-5 py-3">
                      <Badge className={r.status === "Aktif" ? "bg-emerald-100 text-emerald-800" : "bg-slate-100 text-slate-600"}>{r.status}</Badge>
                    </td>
                    <td className="px-5 py-3 text-slate-500">{tanggal(r.last_activity)}</td>
                    <td className="whitespace-nowrap px-5 py-3">
                      <button data-testid={`resident-edit-${i}`} onClick={() => startEditResident(r)}
                        className="mr-2 text-xs font-medium text-emerald-700 hover:underline">Ubah</button>
                      <button data-testid={`resident-delete-${i}`} onClick={() => removeResident(r)}
                        className="text-xs font-medium text-rose-600 hover:underline">Hapus</button>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </div>

      <div className="mt-8">
        <SectionTitle overline="Kelompok" title="Kepala Keluarga" />
        <div className="grid gap-4 md:grid-cols-2 xl:grid-cols-3">
          {households.slice(0, 12).map((h, i) => (
            <div key={h.id} data-testid={`household-${i}`} className="nusa-card p-5">
              <div className="flex items-center justify-between">
                <p className="font-display text-sm font-semibold">{h.code}</p>
                <Badge className="bg-slate-100 text-slate-600">RT {h.rt} / RW {h.rw}</Badge>
              </div>
              <p className="mt-2 text-sm text-slate-700">{h.head_name}</p>
              <p className="mt-0.5 text-xs text-slate-500">{h.address} · {h.members_count} anggota</p>
              <div className="mt-3 flex gap-3">
                <button data-testid={`household-edit-${i}`} onClick={() => startEditHousehold(h)}
                  className="text-xs font-medium text-emerald-700 hover:underline">Ubah</button>
                <button data-testid={`household-delete-${i}`} onClick={() => removeHousehold(h)}
                  className="text-xs font-medium text-rose-600 hover:underline">Hapus</button>
              </div>
            </div>
          ))}
        </div>
      </div>
    </AdminLayout>
  );
}
