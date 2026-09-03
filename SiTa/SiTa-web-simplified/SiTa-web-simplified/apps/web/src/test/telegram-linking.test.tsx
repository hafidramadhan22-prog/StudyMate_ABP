import { screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { describe, expect, it } from "vitest";
import { renderApp } from "./renderApp";

describe("penautan Telegram M1", () => {
  it("menolak token yang tidak valid dengan pemulihan yang jelas", async () => {
    renderApp("/link/telegram?token=invalid");
    expect(
      await screen.findByRole("heading", { name: "Tautan tidak dapat digunakan" }),
    ).toBeInTheDocument();
    expect(screen.getByText(/minta tautan baru melalui bot/i)).toBeInTheDocument();
  });

  it("mempertahankan return-to selama login lalu meminta konfirmasi identitas", async () => {
    const user = userEvent.setup();
    renderApp("/link/telegram?token=demo-link-valid");

    await user.click(
      await screen.findByRole("link", { name: /masuk dan lanjutkan/i }),
    );
    await user.click(
      await screen.findByRole("button", { name: /masuk sebagai dosen/i }),
    );
    const confirm = await screen.findByRole("button", { name: "Tautkan" });
    expect(screen.getByText("dosen.demo@telkomuniversity.ac.id")).toBeInTheDocument();
    await user.click(confirm);
    expect(
      await screen.findByRole("heading", {
        name: /Berhasil! Akun Telegram Anda kini tertaut/i,
      }),
    ).toBeInTheDocument();
  });

  it("membedakan token kedaluwarsa dari token invalid", async () => {
    renderApp("/link/telegram?token=demo-link-expired");
    expect(await screen.findByText(/tautan sudah kedaluwarsa/i)).toBeInTheDocument();
  });

  it("tidak menautkan akun Admin sebagai identitas Telegram dosen", async () => {
    renderApp("/link/telegram?token=demo-link-valid", "admin");
    expect(await screen.findByRole("heading", { name: /Gunakan akun dosen/i })).toBeInTheDocument();
    expect(screen.queryByRole("button", { name: "Tautkan" })).not.toBeInTheDocument();
  });
});
