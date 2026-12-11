import { render, screen, waitFor, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import OrganisationsManagement from "./organisations-management";

const { fauxFetch, invalider } = vi.hoisted(() => ({ fauxFetch: vi.fn(), invalider: vi.fn() }));
vi.mock("@/hooks/useAuthFetch", () => ({ useAuthFetch: () => fauxFetch }));
vi.mock("@/lib/invaliderUtilisateurs", () => ({ invaliderUtilisateurs: invalider }));

const ORGANISMES = [
  {
    _id: "org1", nom: "Formation Plus", adresse: "1 rue Haute", ville: "Lyon", code_postal: "69001",
    contact: "contact@fplus.fr", org_code: "FPLUS", admin_ids: ["a1", "a2"], primary_admin_id: "a1",
    siret: "12345678900012", capital_social_cents: 500_000,
  },
  {
    _id: "org2", nom: "Campus Nord", adresse: "2 rue Basse", ville: "Lille", code_postal: "59000",
    contact: "contact@nord.fr", org_code: "NORD", admin_ids: [],
  },
];

const ADMINS_ORG1 = [
  { _id: "a1", email: "anne@fplus.fr", prenom: "Anne", nom: "Martin", is_active: true, is_primary: true, organism_id: "org1" },
  { _id: "a2", email: "paul@fplus.fr", prenom: "Paul", nom: "Durand", is_active: false, is_primary: false, organism_id: "org1" },
];

const CANDIDATS = [
  { _id: "c1", email: "libre@test.fr", prenom: "Léa", nom: "Libre", is_active: true, organism_id: null },
  { _id: "c2", email: "prise@test.fr", prenom: "Marc", nom: "Pris", is_active: true, organism_id: "org2" },
];

type Appel = { method?: string; body?: string };
type Reponse = (options: Appel) => unknown;

function repondre(remplacements: Record<string, Reponse> = {}) {
  // Les organismes créés apparaissent dans la liste au rechargement suivant
  const crees: unknown[] = [];
  fauxFetch.mockImplementation(async (url: string, options: Appel = {}) => {
    const adresse = new URL(String(url), "http://test");
    const cle = `${options.method ?? "GET"} ${adresse.pathname.replace(/^.*?(\/organismes)/, "$1")}`;
    if (remplacements[cle]) return remplacements[cle](options);
    if (cle === "GET /organismes/") return { success: true, data: [...ORGANISMES, ...crees] };
    if (cle === "GET /organismes/admin-candidates") return { success: true, data: CANDIDATS };
    if (cle === "GET /organismes/org1/admins") return { success: true, data: ADMINS_ORG1 };
    if (cle.startsWith("GET /organismes/") && cle.endsWith("/admins")) return { success: true, data: [] };
    if (cle === "POST /organismes/") {
      const cree = { _id: "org3", ...JSON.parse(options.body ?? "{}") };
      crees.push(cree);
      return { success: true, data: cree };
    }
    return { success: true, data: {} };
  });
}

function appels(methode: string, motif: RegExp) {
  return fauxFetch.mock.calls.filter(([url, options]) => (options?.method ?? "GET") === methode && motif.test(String(url)));
}

function corps(methode: string, motif: RegExp) {
  return JSON.parse(appels(methode, motif)[0][1].body);
}

async function remplirChampsGeneraux(user: ReturnType<typeof userEvent.setup>) {
  await user.type(screen.getByPlaceholderText("ex : Tech Academy Paris"), "Tech Academy");
  await user.type(screen.getByPlaceholderText("ex : 123 Rue de la Paix"), "3 place Neuve");
  await user.type(screen.getByPlaceholderText("ex : Paris"), "Brest");
  await user.type(screen.getByPlaceholderText("ex : 75001"), "29200");
  await user.type(screen.getByPlaceholderText("ex : contact@organisation.com"), "contact@tech.fr");
  // Le code est suggéré à partir du nom : on le remplace par une saisie manuelle
  await user.clear(screen.getByPlaceholderText("ex : ISEN"));
  await user.type(screen.getByPlaceholderText("ex : ISEN"), "TECH");
}

// Carte d'un organisme dans la liste « Organismes existants » : boutons modifier puis supprimer
function carteOrganisme(nom: string) {
  const titre = within(screen.getByRole("heading", { name: "Organismes existants" }).parentElement as HTMLElement)
    .getByRole("heading", { name: nom });
  const [modifier, supprimer] = within(titre.closest(".p-4") as HTMLElement).getAllByRole("button");
  return { modifier, supprimer };
}

let confirmer: ReturnType<typeof vi.spyOn>;
let alerter: ReturnType<typeof vi.spyOn>;

beforeEach(() => {
  fauxFetch.mockReset();
  invalider.mockReset();
  confirmer = vi.spyOn(window, "confirm").mockReturnValue(true);
  alerter = vi.spyOn(window, "alert").mockImplementation(() => {});
  repondre();
});

afterEach(() => {
  confirmer.mockRestore();
  alerter.mockRestore();
});

describe("Organismes : liste et administrateurs", () => {
  it("sélectionne le premier organisme et affiche ses administrateurs", async () => {
    render(<OrganisationsManagement />);

    expect(await screen.findByText("anne@fplus.fr")).toBeInTheDocument();
    expect(screen.getAllByRole("combobox")[0]).toHaveValue("org1");
    const ligneAnne = screen.getByText("anne@fplus.fr").closest("tr") as HTMLElement;
    const lignePaul = screen.getByText("paul@fplus.fr").closest("tr") as HTMLElement;
    expect(within(ligneAnne).getByText("Principal")).toBeInTheDocument();
    expect(within(ligneAnne).queryByRole("button", { name: "Définir principal" })).not.toBeInTheDocument();
    expect(within(lignePaul).getByText("Inactif")).toBeInTheDocument();
    expect(within(lignePaul).getByRole("button", { name: "Définir principal" })).toBeInTheDocument();
  });

  it("ne propose à l'ajout que les administrateurs sans organisme, et recharge après l'ajout", async () => {
    const user = userEvent.setup();
    render(<OrganisationsManagement />);
    await screen.findByText("anne@fplus.fr");

    const candidats = screen.getAllByRole("combobox")[1];
    expect(within(candidats).getAllByRole("option").map((o) => o.textContent)).toEqual([
      "-- Sélectionner un administrateur à ajouter --",
      "Léa Libre (libre@test.fr)",
    ]);
    expect(screen.getByRole("button", { name: "Ajouter" })).toBeDisabled();

    await user.selectOptions(candidats, "c1");
    await user.click(screen.getByRole("button", { name: "Ajouter" }));

    expect(appels("POST", /\/organismes\/org1\/admins\?admin_user_id=c1$/)).toHaveLength(1);
    expect(invalider).toHaveBeenCalled();
    await waitFor(() => expect(appels("GET", /\/organismes\/org1\/admins$/).length).toBeGreaterThan(1));
  });

  it("transfère le rôle principal et retire un administrateur après confirmation", async () => {
    const user = userEvent.setup();
    render(<OrganisationsManagement />);
    await screen.findByText("paul@fplus.fr");
    const lignePaul = () => screen.getByText("paul@fplus.fr").closest("tr") as HTMLElement;

    await user.click(within(lignePaul()).getByRole("button", { name: "Définir principal" }));
    expect(appels("POST", /\/organismes\/org1\/admins\/a2\/transfer-primary$/)).toHaveLength(1);

    confirmer.mockReturnValueOnce(false);
    await user.click(within(lignePaul()).getByRole("button", { name: "Retirer" }));
    expect(appels("DELETE", /\/admins\/a2$/)).toHaveLength(0);

    await user.click(within(lignePaul()).getByRole("button", { name: "Retirer" }));
    expect(confirmer).toHaveBeenLastCalledWith(expect.stringContaining("Retirer Paul Durand"));
    expect(appels("DELETE", /\/organismes\/org1\/admins\/a2$/)).toHaveLength(1);
  });

  it("signale l'échec du chargement des organismes", async () => {
    repondre({ "GET /organismes/": () => ({ success: false, error: "Service indisponible" }) });
    render(<OrganisationsManagement />);

    expect(await screen.findByText("Service indisponible")).toBeInTheDocument();
  });
});

describe("Organismes : création", () => {
  it("crée l'organisme sans administrateur, capital converti en centimes, puis le sélectionne", async () => {
    const user = userEvent.setup();
    render(<OrganisationsManagement />);
    await screen.findByText("anne@fplus.fr");

    await user.click(screen.getByRole("button", { name: /Ajouter un organisme/ }));
    await remplirChampsGeneraux(user);
    await user.type(screen.getByPlaceholderText("ex : 10000"), "10000");
    await user.click(screen.getByRole("button", { name: /Créer/ }));

    expect(await screen.findByText("Organisme créé avec succès.")).toBeInTheDocument();
    expect(corps("POST", /\/organismes\/$/)).toEqual({
      nom: "Tech Academy",
      adresse: "3 place Neuve",
      ville: "Brest",
      code_postal: "29200",
      contact: "contact@tech.fr",
      org_code: "TECH",
      capital_social_cents: 1_000_000,
      admin_assignment: { mode: "none" },
    });
    expect(invalider).toHaveBeenCalled();
    expect(screen.queryByPlaceholderText("ex : Tech Academy Paris")).not.toBeInTheDocument();
    expect(screen.getAllByRole("combobox")[0]).toHaveValue("org3");
  });

  it("refuse un champ obligatoire manquant ou un capital illisible, sans appeler le serveur", async () => {
    const user = userEvent.setup();
    render(<OrganisationsManagement />);
    await screen.findByText("anne@fplus.fr");

    await user.click(screen.getByRole("button", { name: /Ajouter un organisme/ }));
    await user.type(screen.getByPlaceholderText("ex : Tech Academy Paris"), "Tech Academy");
    await user.click(screen.getByRole("button", { name: /Créer/ }));
    expect(screen.getByText("Tous les champs sont obligatoires")).toBeInTheDocument();

    await user.clear(screen.getByPlaceholderText("ex : Tech Academy Paris"));
    await remplirChampsGeneraux(user);
    await user.type(screen.getByPlaceholderText("ex : 10000"), "dix mille");
    await user.click(screen.getByRole("button", { name: /Créer/ }));
    expect(screen.getByText(/Capital social invalide/)).toBeInTheDocument();

    expect(appels("POST", /\/organismes\/$/)).toHaveLength(0);
  });

  it("exige un administrateur choisi en mode « lier », et les trois champs en mode « créer »", async () => {
    const user = userEvent.setup();
    render(<OrganisationsManagement />);
    await screen.findByText("anne@fplus.fr");

    await user.click(screen.getByRole("button", { name: /Ajouter un organisme/ }));
    await remplirChampsGeneraux(user);

    await user.click(screen.getByRole("radio", { name: "Lier un administrateur existant" }));
    await user.click(screen.getByRole("button", { name: /Créer/ }));
    expect(screen.getByText("Veuillez sélectionner un administrateur à affecter")).toBeInTheDocument();

    await user.click(screen.getByRole("radio", { name: "Créer un nouvel administrateur" }));
    await user.type(screen.getByPlaceholderText("ex : Jean"), "Jean");
    await user.click(screen.getByRole("button", { name: /Créer/ }));
    expect(screen.getByText(/Le prénom, le nom et l'email sont obligatoires/)).toBeInTheDocument();

    expect(appels("POST", /\/organismes\/$/)).toHaveLength(0);
  });

  it("en mode « lier », ne propose que les administrateurs sans organisme et envoie le choix", async () => {
    const user = userEvent.setup();
    render(<OrganisationsManagement />);
    await screen.findByText("anne@fplus.fr");

    await user.click(screen.getByRole("button", { name: /Ajouter un organisme/ }));
    await remplirChampsGeneraux(user);
    await user.click(screen.getByRole("radio", { name: "Lier un administrateur existant" }));

    const liste = screen.getByRole("option", { name: "-- Sélectionner un administrateur --" }).parentElement as HTMLElement;
    expect(within(liste).getAllByRole("option").map((o) => o.textContent)).toEqual([
      "-- Sélectionner un administrateur --",
      "Léa Libre (libre@test.fr)",
    ]);

    await user.selectOptions(liste, "c1");
    await user.click(screen.getByRole("button", { name: /Créer/ }));

    expect(await screen.findByText("Organisme créé avec succès. Administrateur affecté.")).toBeInTheDocument();
    expect(corps("POST", /\/organismes\/$/).admin_assignment).toEqual({ mode: "link_existing", admin_user_id: "c1" });
  });

  it("crée un nouvel administrateur et affiche son lien d'activation", async () => {
    repondre({
      "POST /organismes/": () => ({ success: true, data: { _id: "org3", activation_path: "/register?token=abc" } }),
    });
    const user = userEvent.setup();
    render(<OrganisationsManagement />);
    await screen.findByText("anne@fplus.fr");

    await user.click(screen.getByRole("button", { name: /Ajouter un organisme/ }));
    await remplirChampsGeneraux(user);
    await user.click(screen.getByRole("radio", { name: "Créer un nouvel administrateur" }));
    await user.type(screen.getByPlaceholderText("ex : Jean"), "Jean");
    await user.type(screen.getByPlaceholderText("ex : Dupont"), "Dupont");
    await user.type(screen.getByPlaceholderText("ex : admin@organisation.com"), "jean@tech.fr");
    await user.click(screen.getByRole("button", { name: /Créer/ }));

    expect(await screen.findByText("Organisme créé avec succès. Administrateur affecté.")).toBeInTheDocument();
    expect(corps("POST", /\/organismes\/$/).admin_assignment).toEqual({
      mode: "create_new", email: "jean@tech.fr", prenom: "Jean", nom: "Dupont",
    });
    expect(screen.getByText("Lien d'activation à transmettre")).toBeInTheDocument();
    expect(screen.getByText("jean@tech.fr")).toBeInTheDocument();
    expect((document.getElementById("activation-link-field") as HTMLInputElement).value).toMatch(/\/register\?token=abc$/);
  });

  it("explique un refus 422 des informations légales", async () => {
    repondre({ "POST /organismes/": () => ({ success: false, status: 422, error: "Unprocessable" }) });
    const user = userEvent.setup();
    render(<OrganisationsManagement />);
    await screen.findByText("anne@fplus.fr");

    await user.click(screen.getByRole("button", { name: /Ajouter un organisme/ }));
    await remplirChampsGeneraux(user);
    await user.click(screen.getByRole("button", { name: /Créer/ }));

    expect(await screen.findByText(/Informations refusées par le serveur/)).toBeInTheDocument();
    expect(screen.getByPlaceholderText("ex : Tech Academy Paris")).toHaveValue("Tech Academy");
  });
});

describe("Organismes : modification et suppression", () => {
  it("préremplit le formulaire, et efface un champ légal vidé en l'envoyant à null", async () => {
    const user = userEvent.setup();
    render(<OrganisationsManagement />);
    await screen.findByText("anne@fplus.fr");

    await user.click(carteOrganisme("Formation Plus").modifier);
    expect(screen.getByPlaceholderText("ex : Tech Academy Paris")).toHaveValue("Formation Plus");
    expect(screen.getByPlaceholderText("ex : 10000")).toHaveValue("5000");

    await user.clear(screen.getByPlaceholderText("14 chiffres"));
    await user.click(screen.getByRole("button", { name: /Mettre à jour/ }));

    expect(await screen.findByText("Organisme mis à jour avec succès.")).toBeInTheDocument();
    const envoye = corps("PUT", /\/organismes\/org1$/);
    expect(envoye).toMatchObject({ nom: "Formation Plus", siret: null, capital_social_cents: 500_000, siren: null });
    expect(envoye).not.toHaveProperty("admin_assignment");
  });

  it("supprime un organisme seulement après confirmation", async () => {
    const user = userEvent.setup();
    render(<OrganisationsManagement />);
    await screen.findByText("anne@fplus.fr");

    confirmer.mockReturnValueOnce(false);
    await user.click(carteOrganisme("Campus Nord").supprimer);
    expect(appels("DELETE", /\/organismes\/org2$/)).toHaveLength(0);

    await user.click(carteOrganisme("Campus Nord").supprimer);
    expect(appels("DELETE", /\/organismes\/org2$/)).toHaveLength(1);
    expect(await screen.findByText("Organisme supprimé avec succès.")).toBeInTheDocument();
  });
});
