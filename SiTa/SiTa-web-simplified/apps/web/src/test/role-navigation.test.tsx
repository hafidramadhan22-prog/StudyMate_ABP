import { screen, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { describe, expect, it } from "vitest";
import type { UserRole } from "../shared/types/domain";
import { renderApp } from "./renderApp";

interface NavigationCase {
  role: UserRole;
  home: string;
  link: string;
  heading: RegExp;
}

const navigationCases: NavigationCase[] = [
  { role: "lecturer", home: "/events", link: "Event Saya", heading: /^Events$/i },
  { role: "lecturer", home: "/events", link: "Buat Event", heading: /Buat event baru/i },
  { role: "lecturer", home: "/events", link: "Profil", heading: /^Profile$/i },
  { role: "admin", home: "/admin/dashboard", link: "Dashboard", heading: /Pantau aktivitas SiTa/i },
  { role: "admin", home: "/admin/dashboard", link: "Semua Event", heading: /^Semua event$/i },
  { role: "admin", home: "/admin/dashboard", link: "Data Dosen", heading: /^Data dosen$/i },
  { role: "admin", home: "/admin/dashboard", link: "Integrasi", heading: /Dua sistem, batas data yang jelas/i },
];

describe("navigasi dua role", () => {
  it("hanya menandai Buat Event sebagai menu aktif pada form event baru", async () => {
    renderApp("/events/new", "lecturer");
    const navigation = await screen.findByRole("navigation", { name: "Navigasi utama" });
    const createLink = within(navigation).getByRole("link", { name: "Buat Event" });
    const eventsLink = within(navigation).getByRole("link", { name: "Event Saya" });

    expect(createLink).toHaveAttribute("aria-current", "page");
    expect(eventsLink).not.toHaveAttribute("aria-current");
  });

  it("nav admin ringkas: 4 ikon tanpa Availability", async () => {
    renderApp("/admin/dashboard", "admin");
    const navigation = await screen.findByRole("navigation", { name: "Navigasi utama" });
    const labels = within(navigation).getAllByRole("link").map((link) => link.getAttribute("aria-label"));
    expect(labels).toEqual(["Dashboard", "Semua Event", "Data Dosen", "Integrasi"]);
    expect(within(navigation).queryByRole("link", { name: "Availability" })).not.toBeInTheDocument();
  });

  it.each(navigationCases)("$role dapat membuka menu $link", async ({ role, home, link, heading }) => {
    const user = userEvent.setup();
    renderApp(home, role);
    const navigation = await screen.findByRole("navigation", { name: "Navigasi utama" });
    await user.click(within(navigation).getByRole("link", { name: link }));
    expect(await screen.findByRole("heading", { name: heading, level: 1 })).toBeInTheDocument();
    expect(screen.queryByText(/Akses ditolak/i)).not.toBeInTheDocument();
  });
});
