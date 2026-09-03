import { describe, expect, it } from "vitest";
import {
  CALENDAR_CONNECTIONS_STORAGE_KEY,
  calendarService,
} from "../features/integrations/calendar/calendar.service";

describe("integrasi kalender per dosen", () => {
  it("menyimpan koneksi untuk dosen yang dipilih tanpa mengubah dosen lain", async () => {
    const before = await calendarService.list();
    const otherBefore = before.find(
      (connection) => connection.lecturerId === "lecturer-02",
    );

    const connected = await calendarService.connect("demo-lecturer", "google");
    const after = await calendarService.list();

    expect(connected).toMatchObject({
      lecturerId: "demo-lecturer",
      provider: "google",
      status: "connected",
    });
    expect(
      after.find((connection) => connection.lecturerId === "lecturer-02"),
    ).toEqual(otherBefore);
    expect(window.localStorage.getItem(CALENDAR_CONNECTIONS_STORAGE_KEY)).not.toBeNull();
  });

  it("mengembalikan status tidak terhubung setelah koneksi dicabut", async () => {
    await calendarService.connect("demo-lecturer", "microsoft");
    const revoked = await calendarService.revoke("demo-lecturer");

    expect(revoked).toEqual({
      lecturerId: "demo-lecturer",
      provider: null,
      status: "not_connected",
    });
  });
});
