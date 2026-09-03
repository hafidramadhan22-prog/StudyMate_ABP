import type { ManagedUser, User } from "../shared/types/domain";

const faculty = "Fakultas Informatika";

export const mockAccounts: User[] = [
  {
    id: "demo-lecturer",
    name: "Dosen Demo",
    email: "dosen.demo@telkomuniversity.ac.id",
    role: "lecturer",
    faculty,
    studyProgram: "S1 Informatika",
  },
  {
    id: "demo-admin",
    name: "Admin Demo",
    email: "admin.demo@telkomuniversity.ac.id",
    role: "admin",
    faculty,
  },
];

const additionalLecturerCodes = [
  "DSD",
  "DSE",
  "DSF",
  "DSG",
  "DSH",
  "DSI",
  "DSJ",
  "DSK",
  "DSL",
  "DSM",
  "DSN",
  "DSO",
  "DSP",
  "DSQ",
  "DSR",
  "DSS",
] as const;

const studyPrograms = [
  "S1 Informatika",
  "S1 Teknologi Informasi",
  "S1 Rekayasa Perangkat Lunak",
] as const;

const additionalLecturers: ManagedUser[] = additionalLecturerCodes.map(
  (lecturerCode, index) => {
    const lecturerNumber = index + 5;
    const paddedNumber = String(lecturerNumber).padStart(2, "0");
    return {
      id: `lecturer-${paddedNumber}`,
      name: `Dosen ${paddedNumber}`,
      email: `dosen${paddedNumber}@telkomuniversity.ac.id`,
      role: "lecturer",
      faculty,
      studyProgram: studyPrograms[index % studyPrograms.length],
      status: "active",
      lecturerCode,
      telegramLinked: lecturerNumber % 3 !== 0,
      lastActiveAt: `2026-08-${String((index % 4) + 1).padStart(2, "0")}T${String(8 + (index % 8)).padStart(2, "0")}:00:00+07:00`,
    };
  },
);

export const mockUsers: ManagedUser[] = [
  {
    ...mockAccounts[0],
    status: "active",
    lecturerCode: "DMD",
    telegramLinked: true,
    lastActiveAt: "2026-07-31T09:10:00+07:00",
  },
  {
    id: "lecturer-02",
    name: "Dosen 02",
    email: "dosen02@telkomuniversity.ac.id",
    role: "lecturer",
    faculty,
    studyProgram: "S1 Informatika",
    status: "active",
    lecturerCode: "DSA",
    telegramLinked: true,
    lastActiveAt: "2026-07-31T08:45:00+07:00",
  },
  {
    id: "lecturer-03",
    name: "Dosen 03",
    email: "dosen03@telkomuniversity.ac.id",
    role: "lecturer",
    faculty,
    studyProgram: "S1 Teknologi Informasi",
    status: "active",
    lecturerCode: "DSB",
    telegramLinked: false,
    lastActiveAt: "2026-07-30T15:20:00+07:00",
  },
  {
    id: "lecturer-04",
    name: "Dosen 04",
    email: "dosen04@telkomuniversity.ac.id",
    role: "lecturer",
    faculty,
    studyProgram: "S1 Rekayasa Perangkat Lunak",
    status: "active",
    lecturerCode: "DSC",
    telegramLinked: true,
    lastActiveAt: "2026-07-29T11:00:00+07:00",
  },
  ...additionalLecturers,
  {
    ...mockAccounts[1],
    status: "active",
    lastActiveAt: "2026-07-31T09:00:00+07:00",
  },
];
