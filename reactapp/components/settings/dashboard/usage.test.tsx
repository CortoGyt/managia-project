import React from "react";
import { render, screen, waitFor, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { beforeEach, describe, expect, it, vi } from "vitest";
import UsageContent from "./usage";

const { fauxFetch, utilisateur } = vi.hoisted(() => ({
  fauxFetch: vi.fn(),
  utilisateur: { roles: ["SuperAdmin"] as string[] },
}));
vi.mock("@/hooks/useAuthFetch", () => ({ useAuthFetch: () => fauxFetch }));
vi.mock("@/components/user/UserContext", () => ({ useUser: () => ({ user: utilisateur }) }));

// Les listes Radix ne s'ouvrent pas dans jsdom : on les remplace par de vraies listes <select>
vi.mock("@/components/ui/select", () => ({
  Select: ({ value, onValueChange, disabled, children }: {
    value?: string; onValueChange?: (v: string) => void; disabled?: boolean; children: React.ReactNode;
  }) => (
    <select value={value} disabled={disabled} onChange={(e) => onValueChange?.(e.target.value)}>
      {children}
    </select>
  ),
  SelectTrigger: () => null,
  SelectValue: () => null,
  SelectContent: ({ children }: { children: React.ReactNode }) => <>{children}</>,
  SelectItem: ({ value, children }: { value: string; children: React.ReactNode }) => <option value={value}>{children}</option>,
}));

const OPTIONS = {
  available_filters: [
    { id: "org1", type: "organization", name: "Formation Plus" },
    { id: "org2", type: "organization", name: "Campus Nord" },
    { id: "g1", type: "group", name: "Groupe Lyon", organism_id: "org1" },
    { id: "g2", type: "group", name: "Groupe Lille", organism_id: "org2" },
    { id: "u1", type: "user", name: "Anne Martin", organism_id: "org1", group_ids: ["g1"] },
    { id: "u2", type: "user", name: "Paul Durand", organism_id: "org1", group_ids: [] },
    { id: "u3", type: "user", name: "Léa Petit", organism_id: "org2", group_ids: ["g2"] },
  ],
};

const USAGE = {
  total_cost: 1.23456,
  total_requests: 3,
  access_level: "all_users",
  details_limite: 2,
  details: [
    { id: "l1", type: "text", user_email: "anne@test.fr", modelused: "gpt-4o", detail: "Question", tokens_in: 10, tokens_out: 20, total_tokens: 30, cost: 0.5, created_at: "2026-12-05T10:00:00Z" },
    { id: "l2", type: "image", user_email: "paul@test.fr", modelused: "dalle", detail: "", tokens_in: 0, tokens_out: 0, total_tokens: 0, cost: 0.7, created_at: "2026-12-04T10:00:00Z" },
  ],
  resume_par_modele: [
    { name: "dalle", type: "image", requestCount: 1, tokensIn: 0, tokensOut: 0, totalTokens: 0, cost: 0.7 },
    { name: "gpt-4o", type: "text", requestCount: 2, tokensIn: 30, tokensOut: 40, totalTokens: 70, cost: 0.53456 },
  ],
};

const MOIS_COURANT = new Date().toISOString().slice(0, 7);

function repondre({ options = OPTIONS as unknown, usage = USAGE as unknown, optionsKo = false, usageKo = false } = {}) {
  fauxFetch.mockImplementation(async (url: string) => {
    if (String(url).includes("/usage/hierarchy-options")) {
      return optionsKo ? { success: false, error: "Erreur" } : { success: true, data: options };
    }
    return usageKo ? { success: false, error: "Erreur" } : { success: true, data: usage };
  });
}

// Paramètres de la dernière demande de consommation
function derniereDemande() {
  const appels = fauxFetch.mock.calls.filter(([url]) => /\/usage\/hierarchy(\?|$)/.test(String(url)));
  const url = new URL(String(appels[appels.length - 1][0]), "http://test");
  return Object.fromEntries(url.searchParams.entries());
}

function libellesDe(liste: HTMLElement) {
  return within(liste).getAllByRole("option").map((o) => o.textContent);
}

beforeEach(() => {
  fauxFetch.mockReset();
  utilisateur.roles = ["SuperAdmin"];
  repondre();
});

describe("Consommation : SuperAdmin", () => {
  it("charge le mois en cours et affiche totaux, résumé par modèle et historique", async () => {
    render(<UsageContent />);

    expect(await screen.findByText("1.2346")).toBeInTheDocument();
    expect(derniereDemande()).toEqual({ mois: MOIS_COURANT });
    expect(screen.getByText("Accès : Tous les utilisateurs")).toBeInTheDocument();
    expect(screen.getByText("0.53456 €")).toBeInTheDocument();
    expect(screen.getByText("2 dernières sur 3 entrées")).toBeInTheDocument();
    expect(screen.getByRole("columnheader", { name: "Utilisateur" })).toBeInTheDocument();
    expect(screen.getByText("anne@test.fr")).toBeInTheDocument();
  });

  it("filtre en cascade : organisme, puis groupe, puis utilisateur", async () => {
    const user = userEvent.setup();
    render(<UsageContent />);
    await screen.findByText("1.2346");
    const [organisme, groupe, personne] = screen.getAllByRole("combobox");

    await user.selectOptions(organisme, "org1");
    await waitFor(() => expect(derniereDemande()).toEqual({ filter_type: "organization", filter_id: "org1", mois: MOIS_COURANT }));
    expect(libellesDe(groupe)).toEqual(["Tous les groupes", "Groupe Lyon"]);
    expect(libellesDe(personne)).toEqual(["Tous les utilisateurs", "Anne Martin", "Paul Durand"]);

    await user.selectOptions(groupe, "g1");
    await waitFor(() => expect(derniereDemande()).toMatchObject({ filter_type: "group", filter_id: "g1" }));
    expect(libellesDe(personne)).toEqual(["Tous les utilisateurs", "Anne Martin"]);

    await user.selectOptions(personne, "u1");
    await waitFor(() => expect(derniereDemande()).toMatchObject({ filter_type: "user", filter_id: "u1" }));
  });

  it("changer d'organisme remet groupe et utilisateur à zéro, et « Réinitialiser » retire tout filtre", async () => {
    const user = userEvent.setup();
    render(<UsageContent />);
    await screen.findByText("1.2346");
    const [organisme, groupe] = screen.getAllByRole("combobox");

    await user.selectOptions(organisme, "org1");
    await user.selectOptions(groupe, "g1");
    await user.selectOptions(organisme, "org2");
    await waitFor(() => expect(derniereDemande()).toMatchObject({ filter_type: "organization", filter_id: "org2" }));
    expect(groupe).toHaveValue("_all");

    await user.click(screen.getByRole("button", { name: "Réinitialiser les filtres" }));
    await waitFor(() => expect(derniereDemande()).toEqual({ mois: MOIS_COURANT }));
    expect(screen.queryByRole("button", { name: "Réinitialiser les filtres" })).not.toBeInTheDocument();
  });

  it("« Tout l'historique » retire le mois de la demande", async () => {
    const user = userEvent.setup();
    render(<UsageContent />);
    await screen.findByText("1.2346");
    const periode = screen.getAllByRole("combobox")[3];

    expect(libellesDe(periode)).toHaveLength(13);
    await user.selectOptions(periode, "_tout");

    await waitFor(() => expect(derniereDemande()).toEqual({}));
  });
});

describe("Consommation : autres rôles", () => {
  it("l'admin filtre par groupe et utilisateur, sans liste d'organismes", async () => {
    utilisateur.roles = ["Admin"];
    render(<UsageContent />);
    await screen.findByText("1.2346");

    expect(screen.getAllByRole("combobox")).toHaveLength(3);
    expect(screen.getByText("👥 Groupe")).toBeInTheDocument();
    expect(screen.queryByText("🏢 Organisme")).not.toBeInTheDocument();
  });

  it("le formateur voit « Mon groupe »", async () => {
    utilisateur.roles = ["Formateur"];
    render(<UsageContent />);
    await screen.findByText("1.2346");

    expect(screen.getByText("👥 Mon groupe")).toBeInTheDocument();
  });

  it("le formé ne voit que sa consommation et la période, sans colonne Utilisateur", async () => {
    utilisateur.roles = ["Formé"];
    repondre({ usage: { ...USAGE, access_level: "personal" } });
    render(<UsageContent />);
    await screen.findByText("1.2346");

    expect(screen.getAllByRole("combobox")).toHaveLength(1);
    expect(screen.getByText(/Affichage de votre consommation personnelle uniquement/)).toBeInTheDocument();
    expect(screen.getByText("Accès : Personnel")).toBeInTheDocument();
    expect(screen.queryByRole("columnheader", { name: "Utilisateur" })).not.toBeInTheDocument();
  });
});

describe("Consommation : cas dégradés", () => {
  it("signale l'échec du chargement de la consommation sans afficher de faux total", async () => {
    repondre({ usageKo: true });
    render(<UsageContent />);

    expect(await screen.findByText(/Impossible de charger les données de consommation/)).toBeInTheDocument();
    expect(screen.getByText("—")).toBeInTheDocument();
    expect(screen.getAllByText("Données indisponibles")).toHaveLength(2);
  });

  it("signale l'échec du chargement des filtres et masque les listes", async () => {
    repondre({ optionsKo: true });
    render(<UsageContent />);

    expect(await screen.findByText(/Impossible de charger les données de consommation/)).toBeInTheDocument();
    expect(screen.queryByText("🏢 Organisme")).not.toBeInTheDocument();
  });

  it("affiche des messages explicites quand la période est vide", async () => {
    repondre({ usage: { ...USAGE, total_cost: 0, total_requests: 0, details: [], resume_par_modele: [] } });
    render(<UsageContent />);

    expect(await screen.findByText("Aucune donnée d'utilisation")).toBeInTheDocument();
    expect(screen.getByText("Aucun historique disponible")).toBeInTheDocument();
    expect(screen.getByText("0 entrées")).toBeInTheDocument();
  });
});
