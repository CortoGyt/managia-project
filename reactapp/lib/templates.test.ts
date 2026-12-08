import { describe, expect, it } from "vitest";
import { libelleTypeTemplate } from "./templates";

describe("libelleTypeTemplate", () => {
  it("traduit les trois types de template", () => {
    expect(libelleTypeTemplate("video_course")).toBe("Cours Vidéo");
    expect(libelleTypeTemplate("text_course")).toBe("Cours Texte");
    expect(libelleTypeTemplate("image_course")).toBe("Cours Image");
  });

  it("renvoie un type inconnu tel quel et une chaîne vide sans type", () => {
    expect(libelleTypeTemplate("audio_course")).toBe("audio_course");
    expect(libelleTypeTemplate(undefined)).toBe("");
    expect(libelleTypeTemplate("")).toBe("");
  });
});
