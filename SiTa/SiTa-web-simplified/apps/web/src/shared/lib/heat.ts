import type { CSSProperties } from "react";

/*
  Skala panas availability memakai palet terkunci proyek:
  sel kosong mendekati putih, makin penuh makin pekat ke #D32F2F,
  melewati tint #F8BBD0. Teks selalu hitam atau putih agar kontras.
*/
const SOFT: [number, number, number] = [248, 187, 208];
const FULL: [number, number, number] = [211, 47, 47];

export function heatStyle(available: number, total: number): CSSProperties {
  if (available === 0 || total === 0) {
    return {
      backgroundColor: "#ffffff",
      color: "#616161",
      borderColor: "rgba(189, 189, 189, 0.6)",
      boxShadow: "none",
    };
  }
  const ratio = Math.min(1, available / total);
  const mix = (index: number) =>
    Math.round(SOFT[index] + (FULL[index] - SOFT[index]) * ratio);
  const color = `rgb(${mix(0)}, ${mix(1)}, ${mix(2)})`;
  const fg = ratio >= 0.85 ? "#ffffff" : "#000000";
  return {
    backgroundColor: color,
    borderColor: color,
    color: fg,
    boxShadow: ratio >= 1 ? "0 1px 4px rgba(0, 0, 0, 0.18)" : "none",
  };
}
