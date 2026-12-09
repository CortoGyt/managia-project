import { describe, expect, it } from "vitest";
import { messageErreur } from "./erreurs";

describe("messageErreur", () => {
  it("renvoie le message d'une Error", () => {
    expect(messageErreur(new Error("Organisme introuvable"), "Erreur inconnue")).toBe("Organisme introuvable");
  });

  it("renvoie le texte par défaut pour une Error sans message ou une valeur qui n'est pas une Error", () => {
    expect(messageErreur(new Error(""), "Erreur inconnue")).toBe("Erreur inconnue");
    expect(messageErreur("texte brut", "Erreur inconnue")).toBe("Erreur inconnue");
    expect(messageErreur(undefined, "Erreur inconnue")).toBe("Erreur inconnue");
    expect(messageErreur({ message: "objet" }, "Erreur inconnue")).toBe("Erreur inconnue");
  });
});
