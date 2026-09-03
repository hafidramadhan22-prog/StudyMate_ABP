import { screen } from "@testing-library/react";
import { describe, expect, it } from "vitest";
import type { UserRole } from "../shared/types/domain";
import { renderApp } from "./renderApp";

interface RouteCase {
  role: UserRole;
  path: string;
  marker: RegExp;
}

const routeCases: RouteCase[] = [
  { role: "lecturer", path: "/events", marker: /^Events$/i },
  { role: "lecturer", path: "/events/new", marker: /Buat event baru/i },
  { role: "lecturer", path: "/events/event-001", marker: /Sinkronisasi Proyek SiTa/i },
  { role: "lecturer", path: "/availability", marker: /Temukan waktu yang cocok bersama/i },
  { role: "lecturer", path: "/profile", marker: /^Profile$/i },
  { role: "lecturer", path: "/lecturer/events/event-001", marker: /Sinkronisasi Proyek SiTa/i },
  { role: "admin", path: "/admin/dashboard", marker: /Pantau aktivitas SiTa/i },
  { role: "admin", path: "/admin/events", marker: /^Semua event$/i },
  { role: "admin", path: "/admin/events/new", marker: /Buat event sebagai admin/i },
  { role: "admin", path: "/admin/events/event-001", marker: /Sinkronisasi Proyek SiTa/i },
  { role: "admin", path: "/admin/events/event-001/edit", marker: /^Edit event$/i },
  { role: "admin", path: "/admin/availability", marker: /Availability seluruh dosen/i },
  { role: "admin", path: "/admin/users", marker: /^Data dosen$/i },
  { role: "admin", path: "/admin/users/new", marker: /Tambah akun dosen/i },
  { role: "admin", path: "/admin/users/demo-lecturer/edit", marker: /Edit akun dosen/i },
  { role: "admin", path: "/admin/integrations", marker: /Dua sistem, batas data yang jelas/i },
];

describe("route aktif tidak menghasilkan halaman kosong", () => {
  it.each(routeCases)("membuka $path untuk $role", async ({ role, path, marker }) => {
    renderApp(path, role);
    expect(await screen.findByRole("heading", { name: marker, level: 1 })).toBeInTheDocument();
    expect(screen.queryByText(/Akses ditolak/i)).not.toBeInTheDocument();
  });
});
