import { render, screen, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { beforeEach, describe, expect, it, vi } from "vitest";
import Budgets from "./budgets";

// La page passe par useAuthFetch : on fixe ses réponses selon l'adresse et la méthode
const { fauxFetch, utilisateur } = vi.hoisted(() => ({
  fauxFetch: vi.fn(),
  utilisateur: { roles: ["SuperAdmin"] as string[], organism_id: "org1" as string | undefined },
}));
vi.mock("@/hooks/useAuthFetch", () => ({ useAuthFetch: () => fauxFetch }));
vi.mock("@/components/user/UserContext", () => ({ useUser: () => ({ user: utilisateur }) }));

const REGLAGES = {
  taux_usd_eur_micros: 920_000,
  marge_bp: 1500,
  plafond_organisme_centimes: 50_000,
  plafond_utilisateur_centimes: 2_000,
};

const SITUATION = {
  mois: "2026-12",
  consomme_centimes: 12_345,
  reserve_centimes: 500,
  engage_centimes: 12_845,
  plafond_centimes: 50_000,
  plafond_utilisateur_centimes: 2_000,
  marge_bp: 1500,
  lignes_sans_cout: 0,
  depasse: false,
  en_alerte: false,
  surcharges: {},
};

const ORGANISMES = [
  { ...SITUATION, organism_id: "org1", nom: "Formation Plus" },
  {
    ...SITUATION, organism_id: "org2", nom: "Campus Nord", engage_centimes: 50_000, depasse: true,
    lignes_sans_cout: 2, surcharges: { plafond_organisme_centimes: 50_000 },
  },
];

type Appel = { method?: string; body?: string };

function repondre(remplacements: Record<string, (options: Appel) => unknown> = {}) {
  fauxFetch.mockImplementation(async (url: string, options: Appel = {}) => {
    const cle = `${options.method ?? "GET"} ${String(url).replace(/^.*?(\/reglages)/, "$1")}`;
    if (remplacements[cle]) return remplacements[cle](options);
    if (cle === "GET /reglages") return { success: true, data: REGLAGES };
    if (cle === "PUT /reglages") return { success: true, data: JSON.parse(options.body ?? "{}") };
    if (cle === "GET /reglages/consommation") return { success: true, data: ORGANISMES };
    if (cle === "GET /reglages/organismes/org1/consommation") return { success: true, data: SITUATION };
    return { success: true, data: {} };
  });
}

function appels(methode: string, fin: string) {
  return fauxFetch.mock.calls.filter(([url, options]) => (options?.method ?? "GET") === methode && String(url).endsWith(fin));
}

beforeEach(() => {
  fauxFetch.mockReset();
  utilisateur.roles = ["SuperAdmin"];
  utilisateur.organism_id = "org1";
  repondre();
});

describe("Budgets : réglages globaux (SuperAdmin)", () => {
  it("affiche les réglages en euros et en pourcentage", async () => {
    render(<Budgets />);

    expect(await screen.findByDisplayValue("0,92")).toHaveAttribute("id", "taux");
    expect(screen.getByLabelText("Marge")).toHaveValue("15");
    expect(screen.getByLabelText("Plafond mensuel par organisme")).toHaveValue("500,00");
    expect(screen.getByLabelText("Plafond mensuel par utilisateur")).toHaveValue("20,00");
  });

  it("enregistre en convertissant vers les unités de l'API", async () => {
    const user = userEvent.setup();
    render(<Budgets />);
    const marge = screen.getByLabelText("Marge");
    await screen.findByDisplayValue("15");

    await user.clear(marge);
    await user.type(marge, "20,5");
    await user.clear(screen.getByLabelText("Plafond mensuel par organisme"));
    await user.type(screen.getByLabelText("Plafond mensuel par organisme"), "1000,50");
    await user.click(screen.getAllByRole("button", { name: "Enregistrer" })[0]);

    expect(await screen.findByText("Réglages globaux enregistrés.")).toBeInTheDocument();
    expect(JSON.parse(appels("PUT", "/reglages")[0][1].body)).toEqual({
      taux_usd_eur_micros: 920_000,
      marge_bp: 2050,
      plafond_organisme_centimes: 100_050,
      plafond_utilisateur_centimes: 2_000,
    });
  });

  it("refuse un taux de change nul, sans appeler le serveur", async () => {
    const user = userEvent.setup();
    render(<Budgets />);
    await screen.findByDisplayValue("0,92");

    await user.clear(screen.getByLabelText("Taux de change"));
    await user.type(screen.getByLabelText("Taux de change"), "0");
    await user.click(screen.getAllByRole("button", { name: "Enregistrer" })[0]);

    expect(
      await screen.findByText("Une des valeurs saisies n'est pas un nombre valide (le taux doit être supérieur à 0).")
    ).toBeInTheDocument();
    expect(appels("PUT", "/reglages")).toHaveLength(0);
  });

  it("affiche le refus du serveur", async () => {
    const user = userEvent.setup();
    repondre({ "PUT /reglages": () => ({ success: false, status: 422, error: "Plafond trop élevé" }) });
    render(<Budgets />);
    await screen.findByDisplayValue("0,92");

    await user.click(screen.getAllByRole("button", { name: "Enregistrer" })[0]);

    expect(await screen.findByText("Plafond trop élevé")).toBeInTheDocument();
  });
});

describe("Budgets : consommation et réglages propres d'un organisme (SuperAdmin)", () => {
  it("affiche la consommation, le statut et les réglages propres de chaque organisme", async () => {
    render(<Budgets />);

    const campus = (await screen.findByText("Campus Nord")).closest("tr") as HTMLElement;
    expect(within(campus).getByText("(réglages propres)")).toBeInTheDocument();
    expect(within(campus).getByText("2 sans coût")).toBeInTheDocument();
    expect(within(campus).getByText("Plafond atteint")).toBeInTheDocument();
    expect(within(campus).getByText("100 %")).toBeInTheDocument();
    const formation = screen.getByText("Formation Plus").closest("tr") as HTMLElement;
    expect(within(formation).getByText(/123,45/)).toBeInTheDocument();
    expect(within(formation).getByText("Normal")).toBeInTheDocument();
    expect(within(formation).getByText("26 %")).toBeInTheDocument();
  });

  it("fixe un plafond propre et laisse les autres réglages sur la valeur globale", async () => {
    const user = userEvent.setup();
    render(<Budgets />);
    const formation = (await screen.findByText("Formation Plus")).closest("tr") as HTMLElement;

    await user.click(within(formation).getByRole("button", { name: /Modifier/ }));
    const carte = screen.getByText("Réglages de « Formation Plus »").closest("div") as HTMLElement;
    const [caseOrganisme] = within(carte).getAllByRole("checkbox", { name: "Valeur globale" });
    expect(caseOrganisme).toBeChecked();
    await user.click(caseOrganisme);
    const plafond = within(carte).getByLabelText("Plafond mensuel de l'organisme");
    await user.clear(plafond);
    await user.type(plafond, "750");
    await user.click(within(carte).getByRole("button", { name: "Enregistrer" }));

    await vi.waitFor(() => expect(screen.queryByText("Réglages de « Formation Plus »")).not.toBeInTheDocument());
    expect(JSON.parse(appels("PUT", "/reglages/organismes/org1")[0][1].body)).toEqual({
      plafond_organisme_centimes: 75_000,
      plafond_utilisateur_centimes: null,
      marge_bp: null,
    });
    expect(appels("GET", "/reglages/consommation").length).toBeGreaterThanOrEqual(2);
  });
});

describe("Budgets : autres rôles", () => {
  it("montre à un admin le budget de son organisme, en lecture seule", async () => {
    utilisateur.roles = ["Admin"];

    render(<Budgets />);

    expect(await screen.findByText(/Budget de votre organisme/)).toBeInTheDocument();
    expect(screen.getByText(/sur 500,00/)).toBeInTheDocument();
    expect(screen.queryByRole("button", { name: "Enregistrer" })).not.toBeInTheDocument();
    expect(appels("GET", "/reglages")).toHaveLength(0);
  });

  it("prévient un admin quand son budget ne peut pas être chargé", async () => {
    utilisateur.roles = ["Admin"];
    repondre({
      "GET /reglages/organismes/org1/consommation": () => ({ success: false, status: 500, error: "Échec du chargement du budget" }),
    });

    render(<Budgets />);

    expect(await screen.findByText("Échec du chargement du budget")).toBeInTheDocument();
  });

  it("réserve la page aux administrateurs", () => {
    utilisateur.roles = ["Formateur"];

    render(<Budgets />);

    expect(screen.getByText("Accès réservé aux administrateurs.")).toBeInTheDocument();
    expect(fauxFetch).not.toHaveBeenCalled();
  });
});
