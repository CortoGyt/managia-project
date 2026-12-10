import { fireEvent, render, screen, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import TemplatesManagement from "./templates-management";

// La page passe par sessionTemplateService (templates), useAuthFetch (organismes, modèles) et useOrgPreferences
const { service, fauxFetch, utilisateur, preferences } = vi.hoisted(() => ({
  service: {
    getAllTemplates: vi.fn(),
    createTemplate: vi.fn(),
    updateTemplate: vi.fn(),
    deleteTemplate: vi.fn(),
    cloneTemplate: vi.fn(),
  },
  fauxFetch: vi.fn(),
  utilisateur: {
    id: "u1", email: "anne@test.fr", prenom: "Anne", nom: "Dupont",
    roles: ["Admin"] as string[], organism_id: "org1" as string | undefined,
  },
  // Référence stable, comme celle de React Query
  preferences: { allowedModels: ["gpt-mini"] },
}));
vi.mock("@/services/sessionTemplateService", () => ({ sessionTemplateService: service }));
vi.mock("@/hooks/useAuthFetch", () => ({ useAuthFetch: () => fauxFetch }));
vi.mock("@/hooks/useOrgPreferences", () => ({ useOrgPreferences: () => preferences }));
vi.mock("@/components/user/UserContext", () => ({ useUser: () => ({ user: utilisateur }) }));

const TEMPLATES = [
  { _id: "t1", name: "Cours vidéo", description: "Montage", template_type: "video_course", default_duration: 90,
    model_allocation: ["gpt-mini"], organization_id: "org1", created_at: "", updated_at: "" },
  { _id: "t2", name: "Template global", template_type: "text_course", default_duration: 60,
    organization_id: undefined, created_at: "", updated_at: "" },
  { _id: "t3", name: "Template d'Org 2", template_type: "image_course", default_duration: 30,
    organization_id: "org2", created_at: "", updated_at: "" },
];

function ligne(nom: string) {
  return screen.getByText(nom).closest("div.border") as HTMLElement;
}

beforeEach(() => {
  Object.values(service).forEach((fonction) => fonction.mockReset());
  service.getAllTemplates.mockResolvedValue(TEMPLATES);
  service.createTemplate.mockResolvedValue({});
  service.updateTemplate.mockResolvedValue({});
  service.deleteTemplate.mockResolvedValue({ message: "ok" });
  fauxFetch.mockReset().mockImplementation(async (url: string) => {
    if (url.includes("/organismes/")) return { success: true, data: [{ _id: "org1", nom: "Org 1" }, { _id: "org2", nom: "Org 2" }] };
    if (url.includes("/models/active")) {
      return { success: true, data: [{ model_id: "gpt-mini", display_name: "GPT mini" }, { model_id: "interdit", display_name: "Non autorisé" }] };
    }
    return { success: false, error: "inattendu" };
  });
  utilisateur.roles = ["Admin"];
  utilisateur.organism_id = "org1";
  vi.stubGlobal("alert", vi.fn());
});

afterEach(() => {
  vi.unstubAllGlobals();
});

describe("Templates : liste", () => {
  it("charge les templates de l'organisme de l'admin, avec type et durée", async () => {
    render(<TemplatesManagement />);

    expect(await screen.findByText("Cours vidéo")).toBeInTheDocument();
    expect(service.getAllTemplates).toHaveBeenCalledWith("org1");
    expect(within(ligne("Cours vidéo")).getByText(/Durée: 90 min/)).toBeInTheDocument();
    expect(within(ligne("Cours vidéo")).getByRole("button", { name: "Éditer" })).toBeInTheDocument();
  });

  it("montre au SuperAdmin les templates de l'organisme choisi et les templates globaux", async () => {
    const user = userEvent.setup();
    utilisateur.roles = ["SuperAdmin"];
    utilisateur.organism_id = undefined;
    render(<TemplatesManagement />);

    expect(await screen.findByText("Template global")).toBeInTheDocument();
    await vi.waitFor(() => expect(screen.queryByText("Template d'Org 2")).not.toBeInTheDocument());
    expect(service.getAllTemplates).toHaveBeenCalledWith(undefined);

    await user.selectOptions(screen.getByRole("combobox"), "org2");

    expect(screen.getByText("Template d'Org 2")).toBeInTheDocument();
    expect(screen.getByText("Template global")).toBeInTheDocument();
    expect(screen.queryByText("Cours vidéo")).not.toBeInTheDocument();
  });

  it("ne laisse au formateur que la création d'une session", async () => {
    utilisateur.roles = ["Formateur"];

    render(<TemplatesManagement />);

    await screen.findByText("Cours vidéo");
    expect(within(ligne("Cours vidéo")).getByRole("button", { name: "Créer une session" })).toBeInTheDocument();
    expect(screen.queryByRole("button", { name: "Éditer" })).not.toBeInTheDocument();
    expect(screen.queryByRole("button", { name: "Supprimer" })).not.toBeInTheDocument();
    expect(screen.queryByRole("button", { name: "+ Créer un Template" })).not.toBeInTheDocument();
  });

  it("affiche l'erreur de chargement", async () => {
    service.getAllTemplates.mockRejectedValue(new Error("Échec du chargement des templates"));

    render(<TemplatesManagement />);

    expect(await screen.findByText("Échec du chargement des templates")).toBeInTheDocument();
  });
});

describe("Templates : création, édition, suppression", () => {
  async function ouvrirCreation() {
    const user = userEvent.setup();
    render(<TemplatesManagement />);
    await screen.findByText("Cours vidéo");
    await user.click(screen.getByRole("button", { name: "+ Créer un Template" }));
    return { user, panneau: await screen.findByRole("dialog") };
  }

  it("crée le template pour l'organisme, avec les seuls modèles autorisés", async () => {
    const { user, panneau } = await ouvrirCreation();
    expect(within(panneau).queryByText("Non autorisé")).not.toBeInTheDocument();

    await user.type(within(panneau).getByLabelText("Nom du template"), "Atelier texte");
    await user.selectOptions(within(panneau).getByLabelText("Type de template"), "text_course");
    fireEvent.change(within(panneau).getByLabelText("Durée par défaut (minutes)"), { target: { value: "45" } });
    await user.click(within(panneau).getByLabelText("GPT mini"));
    await user.click(within(panneau).getByRole("button", { name: "Créer" }));

    await vi.waitFor(() => expect(alert).toHaveBeenCalledWith("Template créé avec succès"));
    expect(service.createTemplate).toHaveBeenCalledWith({
      name: "Atelier texte",
      template_type: "text_course",
      description: undefined,
      default_duration: 45,
      model_allocation: ["gpt-mini"],
      organization_id: "org1",
    });
    expect(screen.queryByRole("dialog")).not.toBeInTheDocument();
    expect(service.getAllTemplates).toHaveBeenCalledTimes(2);
  });

  it("refuse un nom vide sans appeler le serveur", async () => {
    const { user, panneau } = await ouvrirCreation();

    await user.click(within(panneau).getByRole("button", { name: "Créer" }));

    expect(within(panneau).getByText("Le nom est requis")).toBeInTheDocument();
    expect(service.createTemplate).not.toHaveBeenCalled();
  });

  it("garde le panneau ouvert avec la saisie quand le serveur refuse", async () => {
    service.createTemplate.mockRejectedValue(new Error("Un template porte déjà ce nom"));
    const { user, panneau } = await ouvrirCreation();

    await user.type(within(panneau).getByLabelText("Nom du template"), "Cours vidéo");
    await user.click(within(panneau).getByRole("button", { name: "Créer" }));

    await vi.waitFor(() => expect(alert).toHaveBeenCalledWith("Erreur : Un template porte déjà ce nom"));
    expect(screen.getByRole("dialog")).toBeInTheDocument();
    expect(within(screen.getByRole("dialog")).getByLabelText("Nom du template")).toHaveValue("Cours vidéo");
  });

  it("n'envoie à l'édition ni le nom ni le type, qui sont figés", async () => {
    const user = userEvent.setup();
    render(<TemplatesManagement />);
    await screen.findByText("Cours vidéo");
    await user.click(within(ligne("Cours vidéo")).getByRole("button", { name: "Éditer" }));
    const panneau = await screen.findByRole("dialog");
    expect(within(panneau).getByLabelText("Nom du template")).toBeDisabled();

    fireEvent.change(within(panneau).getByLabelText("Durée par défaut (minutes)"), { target: { value: "120" } });
    await user.click(within(panneau).getByRole("button", { name: "Mettre à jour" }));

    await vi.waitFor(() => expect(service.updateTemplate).toHaveBeenCalledTimes(1));
    expect(service.updateTemplate).toHaveBeenCalledWith("t1", {
      description: "Montage",
      default_duration: 120,
      model_allocation: ["gpt-mini"],
    });
  });

  it("ne supprime qu'après confirmation", async () => {
    const user = userEvent.setup();
    const confirmer = vi.fn(() => false);
    vi.stubGlobal("confirm", confirmer);
    render(<TemplatesManagement />);
    await screen.findByText("Cours vidéo");
    const bouton = within(ligne("Cours vidéo")).getByRole("button", { name: "Supprimer" });

    await user.click(bouton);
    expect(service.deleteTemplate).not.toHaveBeenCalled();

    confirmer.mockReturnValue(true);
    await user.click(bouton);
    await vi.waitFor(() => expect(service.deleteTemplate).toHaveBeenCalledWith("t1"));
    expect(alert).toHaveBeenCalledWith("Template supprimé avec succès");
  });
});
