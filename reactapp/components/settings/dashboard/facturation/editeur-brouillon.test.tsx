import { render, screen, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { beforeEach, describe, expect, it, vi } from "vitest";
import EditeurBrouillon from "./editeur-brouillon";

const { fauxFetch } = vi.hoisted(() => ({ fauxFetch: vi.fn() }));
vi.mock("@/hooks/useAuthFetch", () => ({ useAuthFetch: () => fauxFetch }));

const FACTURE = {
  _id: "f1",
  type: "facture",
  lignes: [
    { description: "Formation IA", quantite_centiemes: 250, prix_unitaire_ht_cents: 12_000, taux_tva_bp: 2000 },
  ],
  date_prestation: "2026-12-01",
  date_echeance: "2026-12-31",
  categorie_operation: "prestation_services",
  conditions_paiement: "Virement à 30 jours",
  taux_penalites_retard_bp: 1000,
  indemnite_recouvrement_cents: null,
  mention_tva: null,
};

const AVOIR = {
  ...FACTURE,
  _id: "a1",
  type: "avoir",
  date_prestation: null,
  date_echeance: null,
  conditions_paiement: null,
  taux_penalites_retard_bp: null,
};

type Appel = { method?: string; body?: string };

function repondre(document: unknown, patch: (options: Appel) => unknown = () => ({ success: true, data: {} })) {
  fauxFetch.mockImplementation(async (_url: string, options: Appel = {}) => {
    if ((options.method ?? "GET") === "PATCH") return patch(options);
    return { success: true, data: document };
  });
}

function patchs() {
  return fauxFetch.mock.calls.filter(([, options]) => options?.method === "PATCH");
}

function corpsEnvoye() {
  return JSON.parse(patchs()[0][1].body);
}

// Champs d'une ligne, repérée par son bouton « Retirer la ligne »
function ligne(index: number) {
  const rangee = screen.getAllByTitle("Retirer la ligne")[index].closest(".grid") as HTMLElement;
  const [description, quantite, prix] = within(rangee).getAllByRole("textbox");
  return { rangee, description, quantite, prix, tva: within(rangee).getByRole("combobox") };
}

function afficher(factureId = "f1") {
  const props = { factureId, onFermer: vi.fn(), onEnregistre: vi.fn() };
  render(<EditeurBrouillon {...props} />);
  return props;
}

beforeEach(() => {
  fauxFetch.mockReset();
  repondre(FACTURE);
});

describe("Éditeur de brouillon : chargement", () => {
  it("convertit les unités de l'API pour la saisie et propose 40 € d'indemnité par défaut", async () => {
    afficher();

    expect(await screen.findByDisplayValue("Formation IA")).toBeInTheDocument();
    expect(screen.getByRole("heading", { name: "Modifier le brouillon de facture" })).toBeInTheDocument();
    expect(ligne(0).quantite).toHaveValue("2,5");
    expect(ligne(0).prix).toHaveValue("120");
    expect(ligne(0).tva).toHaveValue("2000");
    expect(screen.getByDisplayValue("2026-12-01")).toBeInTheDocument();
    expect(screen.getByPlaceholderText("ex : 10")).toHaveValue("10");
    expect(screen.getByPlaceholderText("40 minimum")).toHaveValue("40");
    expect(screen.getByDisplayValue("Virement à 30 jours")).toBeInTheDocument();
  });

  it("affiche l'erreur de chargement et bloque l'enregistrement", async () => {
    fauxFetch.mockResolvedValue({ success: false, error: "Document introuvable" });
    afficher();

    expect(await screen.findByText("Document introuvable")).toBeInTheDocument();
    expect(screen.getByRole("button", { name: "Enregistrer" })).toBeDisabled();
  });
});

describe("Éditeur de brouillon : enregistrement d'une facture", () => {
  it("envoie les lignes et mentions converties vers les unités de l'API", async () => {
    const user = userEvent.setup();
    const props = afficher();
    await screen.findByDisplayValue("Formation IA");

    await user.clear(ligne(0).quantite);
    await user.type(ligne(0).quantite, "1,5");
    await user.clear(ligne(0).prix);
    await user.type(ligne(0).prix, "1 099,99");
    await user.selectOptions(ligne(0).tva, "550");
    await user.clear(screen.getByDisplayValue("Virement à 30 jours"));
    await user.click(screen.getByRole("button", { name: "Enregistrer" }));

    expect(patchs()).toHaveLength(1);
    expect(patchs()[0][0]).toMatch(/\/factures\/f1$/);
    expect(corpsEnvoye()).toEqual({
      lignes: [{ description: "Formation IA", quantite_centiemes: 150, prix_unitaire_ht_cents: 109_999, taux_tva_bp: 550 }],
      categorie_operation: "prestation_services",
      conditions_paiement: null,
      mention_tva: null,
      date_prestation: "2026-12-01",
      date_echeance: "2026-12-31",
      taux_penalites_retard_bp: 1000,
      indemnite_recouvrement_cents: 4000,
    });
    expect(props.onEnregistre).toHaveBeenCalledTimes(1);
  });

  it("ajoute une ligne à 1 unité et 20 %, et refuse de l'envoyer sans description", async () => {
    const user = userEvent.setup();
    const props = afficher();
    await screen.findByDisplayValue("Formation IA");

    await user.click(screen.getByRole("button", { name: /Ajouter une ligne/ }));
    expect(ligne(1).quantite).toHaveValue("1");
    expect(ligne(1).tva).toHaveValue("2000");

    await user.type(ligne(1).prix, "50");
    await user.click(screen.getByRole("button", { name: "Enregistrer" }));

    expect(screen.getByText("Ligne 2 : description manquante.")).toBeInTheDocument();
    expect(patchs()).toHaveLength(0);
    expect(props.onEnregistre).not.toHaveBeenCalled();
  });

  it("refuse une quantité nulle ou un prix illisible, sans appeler le serveur", async () => {
    const user = userEvent.setup();
    afficher();
    await screen.findByDisplayValue("Formation IA");

    await user.clear(ligne(0).quantite);
    await user.type(ligne(0).quantite, "0");
    await user.click(screen.getByRole("button", { name: "Enregistrer" }));
    expect(screen.getByText("Ligne 1 : quantité invalide.")).toBeInTheDocument();

    await user.clear(ligne(0).quantite);
    await user.type(ligne(0).quantite, "2");
    await user.clear(ligne(0).prix);
    await user.type(ligne(0).prix, "abc");
    await user.click(screen.getByRole("button", { name: "Enregistrer" }));
    expect(screen.getByText("Ligne 1 : prix invalide.")).toBeInTheDocument();

    expect(patchs()).toHaveLength(0);
  });

  it("refuse un document sans ligne", async () => {
    const user = userEvent.setup();
    afficher();
    await screen.findByDisplayValue("Formation IA");

    await user.click(screen.getByTitle("Retirer la ligne"));
    await user.click(screen.getByRole("button", { name: "Enregistrer" }));

    expect(screen.getByText("Le document doit comporter au moins une ligne.")).toBeInTheDocument();
    expect(patchs()).toHaveLength(0);
  });

  it("refuse des pénalités au-delà de 100 % et une indemnité négative", async () => {
    const user = userEvent.setup();
    afficher();
    await screen.findByDisplayValue("Formation IA");

    const penalites = screen.getByPlaceholderText("ex : 10");
    await user.clear(penalites);
    await user.type(penalites, "150");
    await user.click(screen.getByRole("button", { name: "Enregistrer" }));
    expect(screen.getByText(/Taux des pénalités de retard invalide/)).toBeInTheDocument();

    await user.clear(penalites);
    const indemnite = screen.getByPlaceholderText("40 minimum");
    await user.clear(indemnite);
    await user.type(indemnite, "-5");
    await user.click(screen.getByRole("button", { name: "Enregistrer" }));
    expect(screen.getByText("Indemnité de recouvrement invalide.")).toBeInTheDocument();

    expect(patchs()).toHaveLength(0);
  });

  it("explique un refus 422 du serveur et relaie les autres erreurs", async () => {
    const user = userEvent.setup();
    repondre(FACTURE, () => ({ success: false, status: 422, error: "Unprocessable" }));
    const props = afficher();
    await screen.findByDisplayValue("Formation IA");

    await user.click(screen.getByRole("button", { name: "Enregistrer" }));
    expect(await screen.findByText(/Valeurs refusées par le serveur/)).toBeInTheDocument();

    repondre(FACTURE, () => ({ success: false, status: 409, error: "Ce document n'est plus un brouillon." }));
    await user.click(screen.getByRole("button", { name: "Enregistrer" }));
    expect(await screen.findByText("Ce document n'est plus un brouillon.")).toBeInTheDocument();
    expect(props.onEnregistre).not.toHaveBeenCalled();
  });
});

describe("Éditeur de brouillon : avoir et fermeture", () => {
  it("un avoir n'a ni dates, ni pénalités, ni conditions, et ne les envoie pas", async () => {
    repondre(AVOIR);
    const user = userEvent.setup();
    afficher("a1");
    await screen.findByDisplayValue("Formation IA");

    expect(screen.getByRole("heading", { name: "Modifier le brouillon d'avoir" })).toBeInTheDocument();
    expect(screen.queryByText("Date de prestation")).not.toBeInTheDocument();
    expect(screen.queryByPlaceholderText("40 minimum")).not.toBeInTheDocument();
    expect(screen.queryByText("Conditions de paiement")).not.toBeInTheDocument();

    await user.click(screen.getByRole("button", { name: "Enregistrer" }));
    expect(Object.keys(corpsEnvoye()).sort()).toEqual(["categorie_operation", "conditions_paiement", "lignes", "mention_tva"]);
  });

  it("« Annuler » ferme l'éditeur sans rien envoyer", async () => {
    const user = userEvent.setup();
    const props = afficher();
    await screen.findByDisplayValue("Formation IA");

    await user.click(screen.getByRole("button", { name: "Annuler" }));

    expect(props.onFermer).toHaveBeenCalledTimes(1);
    expect(patchs()).toHaveLength(0);
  });
});
