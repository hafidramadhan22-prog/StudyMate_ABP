import { screen, waitFor, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { describe, expect, it } from "vitest";
import { MOCK_SESSION_KEY } from "../features/auth/auth.service";
import { renderApp } from "./renderApp";

describe("autentikasi dan RBAC dua role", () => {
  it("menampilkan login minimalis dan hanya dua pilihan role demo", async () => {
    renderApp("/login");

    expect(await screen.findByRole("heading", { name: /Masuk ke SiTa/i, level: 1 })).toBeInTheDocument();
    expect(screen.getByRole("button", { name: /Masuk dengan Google/i })).toBeInTheDocument();
    expect(screen.getByRole("button", { name: /Masuk sebagai Dosen/i })).toBeInTheDocument();
    expect(screen.getByRole("button", { name: /Masuk sebagai Admin/i })).toBeInTheDocument();
    expect(screen.queryByText(/Koordinator/i)).not.toBeInTheDocument();
  });

  it.each([
    ["Dosen", /^Events$/i],
    ["Admin", /Pantau aktivitas SiTa/i],
  ])("mengarahkan akun %s ke ruang kerja yang benar", async (roleLabel, heading) => {
    const user = userEvent.setup();
    renderApp("/login");

    await user.click(await screen.findByRole("button", { name: new RegExp(`Masuk sebagai ${roleLabel}`, "i") }));
    expect(await screen.findByRole("heading", { name: heading, level: 1 })).toBeInTheDocument();
  });

  it("mengabaikan tujuan Koordinator lama setelah Admin masuk", async () => {
    const user = userEvent.setup();
    renderApp("/login", undefined, { from: { pathname: "/coordinator/requests" } });

    await user.click(await screen.findByRole("button", { name: /Masuk sebagai Admin/i }));
    expect(await screen.findByRole("heading", { name: /Pantau aktivitas SiTa/i })).toBeInTheDocument();
    expect(screen.queryByText(/Akses ditolak/i)).not.toBeInTheDocument();
  });

  it("membersihkan sesi Koordinator lama tanpa membuat halaman error", async () => {
    window.localStorage.setItem(
      MOCK_SESSION_KEY,
      JSON.stringify({
        id: "legacy-coordinator",
        name: "Akun Lama",
        email: "legacy@telkomuniversity.ac.id",
        role: "coordinator",
      }),
    );

    renderApp("/");

    expect(await screen.findByRole("heading", { name: /Masuk ke SiTa/i, level: 1 })).toBeInTheDocument();
    expect(window.localStorage.getItem(MOCK_SESSION_KEY)).toBeNull();
  });

  it("mencegah Dosen membuka ruang Admin", async () => {
    renderApp("/admin/dashboard", "lecturer");
    expect(await screen.findByText(/403.*Akses ditolak/i)).toBeInTheDocument();
  });

  it("mencegah Admin membuka ruang Dosen", async () => {
    renderApp("/events", "admin");
    expect(await screen.findByText(/403.*Akses ditolak/i)).toBeInTheDocument();
  });

  it.each([
    ["lecturer", /Temukan waktu yang cocok bersama/i],
    ["admin", /Availability seluruh dosen/i],
  ] as const)("mengarahkan route availability lama sesuai role %s", async (role, heading) => {
    renderApp("/availability", role);
    expect(await screen.findByRole("heading", { name: heading, level: 1 })).toBeInTheDocument();
  });

  it("memigrasi route /lecturer/* lama ke route baru", async () => {
    renderApp("/lecturer/events/event-001", "lecturer");
    expect(await screen.findByRole("heading", { name: /Sinkronisasi Proyek SiTa/i, level: 1 })).toBeInTheDocument();
  });

  it("menampilkan navigasi dosen hanya tiga menu", async () => {
    renderApp("/events", "lecturer");
    const navigation = await screen.findByRole("navigation", { name: "Navigasi utama" });
    expect(within(navigation).getByRole("link", { name: "Event Saya" })).toBeInTheDocument();
    expect(within(navigation).getByRole("link", { name: "Buat Event" })).toBeInTheDocument();
    expect(within(navigation).getByRole("link", { name: "Profil" })).toBeInTheDocument();
    expect(within(navigation).queryByRole("link", { name: "Data Dosen" })).not.toBeInTheDocument();
    expect(within(navigation).queryByRole("link", { name: "Availability" })).not.toBeInTheDocument();
  });

  it("logout menghapus sesi demo", async () => {
    const user = userEvent.setup();
    renderApp("/events", "lecturer");
    const navigation = await screen.findByRole("navigation", { name: "Navigasi utama" });
    await user.click(within(navigation).getByRole("link", { name: "Profil" }));
    await user.click(await screen.findByRole("button", { name: "Keluar" }));

    await waitFor(() => expect(window.localStorage.getItem(MOCK_SESSION_KEY)).toBeNull());
    expect(await screen.findByRole("heading", { name: /Masuk ke SiTa/i, level: 1 })).toBeInTheDocument();
  });
});