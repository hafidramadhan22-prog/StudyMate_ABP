import { screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { describe, expect, it } from "vitest";
import { renderApp } from "./renderApp";

describe("penghubungan Google (kode dosen + OTP)", () => {
  it("kode yang tidak diketahui menampilkan pesan kesalahan", async () => {
    renderApp("/auth/bridge?googleSub=sub-xyz&googleEmail=ghibli@gmail.com");
    const user = userEvent.setup();
    await screen.findByLabelText("Kode dosen");
    await user.type(screen.getByLabelText("Kode dosen"), "ZZZ");
    await user.click(screen.getByRole("button", { name: "Lanjut" }));
    expect(await screen.findByRole("alert")).toHaveTextContent("tidak dikenal");
  });

  it("kode benar → konfirmasi nama → OTP → selesai → masuk ke ruang kerja dosen", async () => {
    renderApp("/auth/bridge?googleSub=sub-xyz&googleEmail=ghibli@gmail.com");
    const user = userEvent.setup();
    await user.type(await screen.findByLabelText("Kode dosen"), "dmd");
    await user.click(screen.getByRole("button", { name: "Lanjut" }));

    const confirmation = await screen.findByText(/Berdasarkan database kami/i);
    expect(confirmation).toHaveTextContent("Dosen Demo");
    expect(confirmation).toHaveTextContent("dose…@telkomuniversity.ac.id");
    await user.click(screen.getByRole("button", { name: /Ya, itu saya/i }));

    await user.type(await screen.findByLabelText("Kode verifikasi"), "000000");
    await user.click(screen.getByRole("button", { name: /Verifikasi/i }));

    expect(await screen.findByText(/berhasil dihubungkan/i)).toBeInTheDocument();
    await user.click(screen.getByRole("button", { name: /Lanjut ke ruang kerja/i }));
    expect(await screen.findByRole("heading", { name: /^Events$/i, level: 1 })).toBeInTheDocument();
  });

  it("tanpa googleSub dialihkan kembali ke halaman login", async () => {
    renderApp("/auth/bridge");
    expect(await screen.findByRole("button", { name: /Masuk dengan Google/i })).toBeInTheDocument();
  });
});

describe("login admin (password bersama)", () => {
  it("admin dapat masuk dan tiba di dashboard", async () => {
    renderApp("/admin/login");
    const user = userEvent.setup();
    await user.type(
      await screen.findByLabelText("Email admin"),
      "admin.demo@telkomuniversity.ac.id",
    );
    await user.type(screen.getByLabelText("Kata sandi"), "rahasia");
    await user.click(screen.getByRole("button", { name: /^Masuk$/i }));
    expect(
      await screen.findByRole("heading", { name: /Pantau aktivitas SiTa/i, level: 1 }),
    ).toBeInTheDocument();
  });

  it("sudah login sebagai admin langsung menuju dashboard, tanpa form", async () => {
    renderApp("/admin/login", "admin");
    expect(
      await screen.findByRole("heading", { name: /Pantau aktivitas SiTa/i, level: 1 }),
    ).toBeInTheDocument();
    expect(screen.queryByRole("button", { name: /^Masuk$/i })).not.toBeInTheDocument();
  });
});

describe("login pengurus: link masuk sebagai admin", () => {
  it("halaman login dosen menyediakan tautan ke login admin", async () => {
    renderApp("/login");
    const link = await screen.findByRole("link", { name: /Masuk sebagai Admin/i });
    expect(link).toHaveAttribute("href", "/admin/login");
  });
});