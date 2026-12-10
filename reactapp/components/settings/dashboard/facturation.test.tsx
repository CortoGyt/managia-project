import { render, screen, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import Facturation from "./facturation";

// La page passe par useAuthFetch : on fixe ses réponses selon l'adresse appelée. Les panneaux de création,
// d'édition et de consommation mensuelle font leurs propres appels : on les remplace par des éléments vides.
const { fauxFetch, utilisateur } = vi.hoisted(() => ({
  fauxFetch: vi.fn(),
  utilisateur: { roles: ["Admin"] as string[] },
}));
vi.mock("@/hooks/useAuthFetch", () => ({ useAuthFetch: () => fauxFetch }));
vi.mock("@/components/user/UserContext", () => ({ useUser: () => ({ user: utilisateur }) }));
vi.mock("@/components/settings/dashboard/facturation/consommation-mensuelle", () => ({ default: () => null }));
vi.mock("@/components/settings/dashboard/facturation/nouvelle-facture", () => ({ default: () => null }));
vi.mock("@/components/settings/dashboard/facturation/editeur-brouillon", () => ({ default: () => null }));

const BROUILLON = {
  _id: "f1", type: "facture", statut: "brouillon", numero: null, client_id: "org1", client: null,
  total_ht_cents: 10000, total_ttc_cents: 12000, date_emission: null, created_at: "2026-12-01T10:00:00Z",
};
const EMISE = {
  _id: "f2", type: "facture", statut: "emise", numero: "F-2026-0001", client_id: "org1", client: { nom: "Formation Plus" },
  total_ht_cents: 25050, total_ttc_cents: 30060, date_emission: "2026-12-02T10:00:00Z", created_at: "2026-12-01T10:00:00Z",
};
const PAYEE = { ...EMISE, _id: "f3", statut: "payee", numero: "F-2026-0002" };
const AVOIR = { ...EMISE, _id: "f4", type: "avoir", numero: "A-2026-0001" };

// Réponses par défaut : la liste demandée et les organismes ; une action réussit
function repondre(factures: unknown[]) {
  fauxFetch.mockImplementation(async (url: string, options?: { method?: string }) => {
    if (url.includes("/organismes/")) return { success: true, data: [{ _id: "org1", nom: "Formation Plus" }] };
    if (url.includes("/factures/?")) return { success: true, data: factures };
    return { success: true, data: {}, method: options?.method };
  });
}

function ligne(numeroOuClient: string) {
  return screen.getAllByRole("row").find((tr) => within(tr).queryByText(numeroOuClient)) as HTMLElement;
}

beforeEach(() => {
  fauxFetch.mockReset();
  utilisateur.roles = ["Admin"];
});

afterEach(() => {
  vi.unstubAllGlobals();
});

describe("Facturation : liste vue par un admin d'organisme", () => {
  it("affiche les documents avec les montants en euros, sans actions ni brouillons", async () => {
    repondre([EMISE, PAYEE]);

    render(<Facturation />);

    expect(await screen.findByText("F-2026-0001")).toBeInTheDocument();
    expect(within(ligne("F-2026-0001")).getByText("Émise")).toBeInTheDocument();
    expect(within(ligne("F-2026-0001")).getByText(/250,50/)).toBeInTheDocument();
    expect(within(ligne("F-2026-0001")).getByText(/300,60/)).toBeInTheDocument();
    expect(screen.queryByText("Actions")).not.toBeInTheDocument();
    expect(screen.queryByRole("button", { name: "Nouvelle facture" })).not.toBeInTheDocument();
    expect(screen.queryByRole("option", { name: "Brouillons" })).not.toBeInTheDocument();
    expect(fauxFetch.mock.calls.some(([url]) => String(url).includes("/organismes/"))).toBe(false);
  });

  it("dit qu'il n'y a aucun document", async () => {
    repondre([]);

    render(<Facturation />);

    expect(await screen.findByText("Aucun document.")).toBeInTheDocument();
  });

  it("prévient quand la liste ne peut pas être chargée", async () => {
    fauxFetch.mockResolvedValue({ success: false, status: 500, error: "Erreur serveur" });

    render(<Facturation />);

    expect(await screen.findByText("Impossible de charger les factures.")).toBeInTheDocument();
  });

  it("recharge la liste avec le statut choisi", async () => {
    const user = userEvent.setup();
    repondre([EMISE]);
    render(<Facturation />);
    await screen.findByText("F-2026-0001");

    await user.selectOptions(screen.getByLabelText("Statut"), "payee");

    await vi.waitFor(() =>
      expect(fauxFetch).toHaveBeenLastCalledWith(expect.stringContaining("/factures/?limit=200&statut=payee"), { method: "GET" })
    );
  });
});

describe("Facturation : actions du SuperAdmin", () => {
  beforeEach(() => {
    utilisateur.roles = ["SuperAdmin"];
  });

  it("propose les actions selon le type et le statut, et nomme le client d'un brouillon", async () => {
    repondre([BROUILLON, EMISE, PAYEE, AVOIR]);

    render(<Facturation />);

    await screen.findByText("F-2026-0001");
    const brouillon = screen.getAllByRole("row").find((tr) => within(tr).queryByText("Brouillon")) as HTMLElement;
    expect(await within(brouillon).findByText("Formation Plus")).toBeInTheDocument();
    for (const nom of ["Modifier", "Émettre", "Supprimer"]) {
      expect(within(brouillon).getByRole("button", { name: nom })).toBeInTheDocument();
    }
    expect(within(ligne("F-2026-0001")).getByRole("button", { name: "Marquer payée" })).toBeInTheDocument();
    expect(within(ligne("F-2026-0001")).getByRole("button", { name: "Créer un avoir" })).toBeInTheDocument();
    expect(within(ligne("F-2026-0002")).getByRole("button", { name: "Créer un avoir" })).toBeInTheDocument();
    expect(within(ligne("F-2026-0002")).queryByRole("button", { name: "Marquer payée" })).not.toBeInTheDocument();
    expect(within(ligne("A-2026-0001")).queryByRole("button", { name: "Créer un avoir" })).not.toBeInTheDocument();
  });

  it("n'émet rien si la confirmation est refusée", async () => {
    const user = userEvent.setup();
    vi.stubGlobal("confirm", vi.fn(() => false));
    repondre([BROUILLON]);
    render(<Facturation />);

    await user.click(await screen.findByRole("button", { name: "Émettre" }));

    expect(fauxFetch.mock.calls.some(([url]) => String(url).includes("/emettre"))).toBe(false);
  });

  it("émet le brouillon après confirmation, puis recharge la liste", async () => {
    const user = userEvent.setup();
    vi.stubGlobal("confirm", vi.fn(() => true));
    repondre([BROUILLON]);
    render(<Facturation />);

    await user.click(await screen.findByRole("button", { name: "Émettre" }));

    expect(await screen.findByText("Document émis.")).toBeInTheDocument();
    expect(fauxFetch).toHaveBeenCalledWith(expect.stringContaining("/factures/f1/emettre"), { method: "POST" });
    const chargements = fauxFetch.mock.calls.filter(([url]) => String(url).includes("/factures/?"));
    expect(chargements.length).toBeGreaterThanOrEqual(2);
  });

  it("affiche le refus du serveur quand l'action échoue", async () => {
    const user = userEvent.setup();
    vi.stubGlobal("confirm", vi.fn(() => true));
    repondre([EMISE]);
    const listeEtOrganismes = fauxFetch.getMockImplementation()!;
    fauxFetch.mockImplementation(async (url: string, options?: { method?: string }) =>
      String(url).includes("/marquer-payee")
        ? { success: false, status: 409, error: "Cette facture est déjà payée." }
        : listeEtOrganismes(url, options)
    );
    render(<Facturation />);

    await user.click(await screen.findByRole("button", { name: "Marquer payée" }));

    expect(await screen.findByText("Cette facture est déjà payée.")).toBeInTheDocument();
    expect(screen.queryByText("Facture marquée payée.")).not.toBeInTheDocument();
  });
});
