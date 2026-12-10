import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { beforeEach, describe, expect, it, vi } from "vitest";
import ActiveSessions from "./fetchSessions";

// La page passe par useAuthFetch : on fixe ses réponses selon l'adresse appelée
const { fauxFetch } = vi.hoisted(() => ({ fauxFetch: vi.fn() }));
vi.mock("@/hooks/useAuthFetch", () => ({ useAuthFetch: () => fauxFetch }));

const ADMIN = { id: "a1", roles: ["Admin"], organism_id: "org1", group_ids: [] };

// Dates relatives à aujourd'hui : une session finie, deux en cours
const jours = (n: number) => new Date(Date.now() + n * 86_400_000).toISOString();
const SESSIONS = [
  { _id: "s1", session_name: "Finie", formateur_name: "Anne", organization_id: "org1", group_id: "g1",
    start_time: jours(-30), end_time: jours(-2) },
  { _id: "s2", session_name: "Ancienne en cours", formateur_name: "Anne", organization_id: "org1", group_id: "g2",
    start_time: jours(-10), end_time: jours(10) },
  { _id: "s3", session_name: "Récente en cours", formateur_name: "Luc", organization_id: "org1", group_id: "g3",
    start_time: jours(-1), end_time: jours(10) },
];

function repondre(membresParGroupe: Record<string, unknown>) {
  fauxFetch.mockImplementation(async (url: string) => {
    if (url.includes("/users/users/me")) return { success: true, data: ADMIN };
    if (url.includes("/sessions/all_session/")) return { success: true, data: SESSIONS };
    const groupe = url.match(/\/groups\/([^/]+)\/members\/details/)?.[1];
    if (groupe && groupe in membresParGroupe) return membresParGroupe[groupe];
    return { success: false, error: "inattendu" };
  });
}

const VIDE = { success: true, data: [] };

beforeEach(() => {
  fauxFetch.mockReset();
});

describe("Suivi des sessions", () => {
  it("affiche les sessions en cours d'abord, puis les terminées", async () => {
    repondre({ g1: VIDE, g2: VIDE, g3: VIDE });

    render(<ActiveSessions />);

    const titres = (await screen.findAllByRole("button")).map((b) => b.textContent);
    expect(titres).toEqual([
      expect.stringContaining("Récente en cours (Luc)"),
      expect.stringContaining("Ancienne en cours (Anne)"),
      expect.stringContaining("Finie (Anne)"),
    ]);
  });

  it("dit si les participants manquent ou n'ont pas pu être chargés", async () => {
    const user = userEvent.setup();
    repondre({ g1: VIDE, g2: { success: false, error: "Erreur serveur" }, g3: VIDE });
    render(<ActiveSessions />);

    await user.click(await screen.findByRole("button", { name: /Ancienne en cours/ }));
    expect(screen.getByText("Impossible de charger les participants de cette session.")).toBeInTheDocument();

    await user.click(screen.getByRole("button", { name: /Récente en cours/ }));
    expect(screen.getByText("Aucun participant dans le groupe de cette session.")).toBeInTheDocument();
  });

  it("nomme le bouton de renvoi de l'invitation de chaque participant", async () => {
    const user = userEvent.setup();
    repondre({
      g1: VIDE,
      g2: VIDE,
      g3: { success: true, data: [{ id: "u2", email: "luc@test.fr", roles: ["Formé"] }] },
    });
    render(<ActiveSessions />);

    await user.click(await screen.findByRole("button", { name: /Récente en cours/ }));

    expect(screen.getByRole("button", { name: "Renvoyer l'invitation à luc@test.fr" })).toBeInTheDocument();
  });
});
