import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { trierSessions } from "./sessions";

const session = (nom: string, debut: string, fin: string, status?: string) => ({
  nom, start_time: debut, end_time: fin, status,
});

beforeEach(() => {
  vi.useFakeTimers();
  vi.setSystemTime(new Date("2026-12-10T12:00:00Z"));
});

afterEach(() => {
  vi.useRealTimers();
});

describe("trierSessions", () => {
  it("met les sessions en cours avant les terminées, les plus récentes en tête", () => {
    const sessions = [
      session("finie en novembre", "2026-11-01T09:00:00Z", "2026-11-30T17:00:00Z"),
      session("en cours depuis le 1er", "2026-12-01T09:00:00Z", "2026-12-31T17:00:00Z"),
      session("finie hier", "2026-12-01T09:00:00Z", "2026-12-09T17:00:00Z"),
      session("en cours depuis le 8", "2026-12-08T09:00:00Z", "2026-12-20T17:00:00Z"),
    ];

    expect(trierSessions(sessions).map((s) => s.nom)).toEqual([
      "en cours depuis le 8",
      "en cours depuis le 1er",
      "finie hier",
      "finie en novembre",
    ]);
  });

  it("classe parmi les terminées une session marquée « Terminé » avant sa date de fin", () => {
    const sessions = [
      session("arrêtée", "2026-12-01T09:00:00Z", "2026-12-31T17:00:00Z", "Terminé"),
      session("en cours", "2026-12-01T09:00:00Z", "2026-12-31T17:00:00Z"),
    ];

    expect(trierSessions(sessions).map((s) => s.nom)).toEqual(["en cours", "arrêtée"]);
  });

  it("ne modifie pas la liste reçue", () => {
    const sessions = [
      session("finie", "2026-11-01T09:00:00Z", "2026-11-30T17:00:00Z"),
      session("en cours", "2026-12-01T09:00:00Z", "2026-12-31T17:00:00Z"),
    ];

    trierSessions(sessions);

    expect(sessions.map((s) => s.nom)).toEqual(["finie", "en cours"]);
  });
});
