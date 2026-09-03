import { screen, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { describe, expect, it } from "vitest";
import { renderApp } from "./renderApp";

describe("CRUD admin Web Scheduling", () => {
  it("membuat, mencari, menonaktifkan, dan mengaktifkan kembali akun dosen", async () => {
    const user = userEvent.setup();
    renderApp("/admin/users/new", "admin");

    await user.type(await screen.findByLabelText("Nama lengkap *"), "Dosen Pengujian");
    await user.type(screen.getByLabelText("Email kampus *"), "dosen.pengujian@telkomuniversity.ac.id");
    await user.type(screen.getByLabelText(/Kode dosen/), "TST");
    await user.click(screen.getByRole("button", { name: "Simpan akun" }));

    expect(await screen.findByRole("heading", { name: "Data dosen" })).toBeInTheDocument();
    const row = screen.getByText("Dosen Pengujian").closest("tr");
    expect(row).not.toBeNull();
    expect(within(row!).getByText("TST")).toBeInTheDocument();

    await user.click(within(row!).getByRole("button", { name: /Nonaktifkan/ }));
    await user.click(within(screen.getByRole("dialog")).getByRole("button", { name: "Nonaktifkan" }));
    expect(await screen.findByText(/Dosen Pengujian dinonaktifkan/)).toBeInTheDocument();

    const inactiveRow = screen.getByText("Dosen Pengujian").closest("tr");
    expect(within(inactiveRow!).getByText("Nonaktif")).toBeInTheDocument();
    await user.click(within(inactiveRow!).getByRole("button", { name: /Aktifkan/ }));
    await user.click(within(screen.getByRole("dialog")).getByRole("button", { name: "Aktifkan" }));
    expect(await screen.findByText(/Dosen Pengujian diaktifkan kembali/)).toBeInTheDocument();
  });

  it("admin membuat dan membatalkan event web tanpa memberi aksi availability", async () => {
    const user = userEvent.setup();
    renderApp("/admin/events/new", "admin");

    await user.type(await screen.findByLabelText("Nama event *"), "Rapat Pengujian Admin");
    await user.type(screen.getByLabelText("Agenda *"), "Menguji alur pengelolaan event oleh admin.");
    await user.type(screen.getByLabelText("Lokasi atau media *"), "Ruang Rapat A");
    await user.click(screen.getByRole("button", { name: /Dosen 02/ }));
    await user.click(screen.getByRole("button", { name: /Simpan event/ }));

    expect(await screen.findByRole("heading", { name: "Rapat Pengujian Admin" })).toBeInTheDocument();
    expect(screen.queryByRole("button", { name: /Isi availability/i })).not.toBeInTheDocument();
    await user.click(screen.getByRole("button", { name: "Batalkan" }));
    await user.click(screen.getByRole("button", { name: "Batalkan event" }));
    expect(await screen.findByText(/Event dibatalkan/)).toBeInTheDocument();
  });

  it("menjelaskan batas dua database pada halaman integrasi", async () => {
    renderApp("/admin/integrations", "admin");
    expect(await screen.findByRole("heading", { name: /Dua sistem, batas data yang jelas/i })).toBeInTheDocument();
    expect(screen.getByText(/database jadwal yang berbeda/i)).toBeInTheDocument();
    expect(screen.getByText(/hanya berisi kode, nama, dan status aktif/i)).toBeInTheDocument();
    expect(screen.queryByText(/data meeting yang sama/i)).not.toBeInTheDocument();
  });

  it("dosen ditolak dari form CRUD admin", async () => {
    renderApp("/admin/users/new", "lecturer");
    expect(await screen.findByText(/403 · Akses ditolak/i)).toBeInTheDocument();
  });
});
