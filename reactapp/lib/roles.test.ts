import { describe, expect, it } from "vitest";
import { ROLES_PAR_PAGE, libelleRole, peutAcceder, typeModeleVisible } from "./roles";

describe("libelleRole", () => {
  it("traduit les rôles connus", () => {
    expect(libelleRole("SuperAdmin")).toBe("Super administrateur");
    expect(libelleRole("Admin")).toBe("Administrateur");
    expect(libelleRole("Formateur")).toBe("Formateur");
    expect(libelleRole("Formé")).toBe("Formé");
  });

  it("renvoie un rôle inconnu tel quel", () => {
    expect(libelleRole("Invité")).toBe("Invité");
  });
});

describe("peutAcceder", () => {
  it("réserve les organismes et les sauvegardes au SuperAdmin", () => {
    for (const page of ["/organizations", "/sauvegardes"]) {
      expect(peutAcceder(["SuperAdmin"], page)).toBe(true);
      expect(peutAcceder(["Admin"], page)).toBe(false);
      expect(peutAcceder(["Formateur"], page)).toBe(false);
      expect(peutAcceder(["Formé"], page)).toBe(false);
    }
  });

  it("ouvre modèles, budgets et facturation au SuperAdmin et à l'Admin seulement", () => {
    for (const page of ["/models", "/budgets", "/facturation"]) {
      expect(peutAcceder(["SuperAdmin"], page)).toBe(true);
      expect(peutAcceder(["Admin"], page)).toBe(true);
      expect(peutAcceder(["Formateur"], page)).toBe(false);
      expect(peutAcceder(["Formé"], page)).toBe(false);
    }
  });

  it("ferme sessions, groupes et utilisateurs au Formé", () => {
    for (const page of ["/sessions", "/groups", "/users"]) {
      expect(peutAcceder(["Formateur"], page)).toBe(true);
      expect(peutAcceder(["Formé"], page)).toBe(false);
    }
  });

  it("ouvre à tous une page absente de la liste", () => {
    expect(peutAcceder(["Formé"], "/conversation")).toBe(true);
    expect(peutAcceder(undefined, "/conversation")).toBe(true);
  });

  it("refuse une page protégée sans rôle", () => {
    expect(peutAcceder(undefined, "/models")).toBe(false);
    expect(peutAcceder([], "/models")).toBe(false);
  });

  it("suffit qu'un des rôles soit autorisé", () => {
    expect(peutAcceder(["Formé", "Admin"], "/budgets")).toBe(true);
  });

  it("ne liste que des rôles existants", () => {
    const connus = ["SuperAdmin", "Admin", "Formateur", "Formé"];
    for (const roles of Object.values(ROLES_PAR_PAGE)) {
      for (const role of roles) {
        expect(connus).toContain(role);
      }
    }
  });
});

describe("typeModeleVisible", () => {
  const modeles = { text: [{ id: "m1" }] };

  it("montre tout au SuperAdmin et à l'Admin", () => {
    expect(typeModeleVisible(["SuperAdmin"], "video", {}, true)).toBe(true);
    expect(typeModeleVisible(["Admin"], "image", {}, true)).toBe(true);
  });

  it("ne masque rien tant que les modèles ne sont pas chargés", () => {
    expect(typeModeleVisible(["Formé"], "video", {}, false)).toBe(true);
  });

  it("montre aux autres seulement les types disponibles", () => {
    expect(typeModeleVisible(["Formé"], "text", modeles, true)).toBe(true);
    expect(typeModeleVisible(["Formé"], "image", modeles, true)).toBe(false);
    expect(typeModeleVisible(["Formateur"], "video", modeles, true)).toBe(false);
  });
});
